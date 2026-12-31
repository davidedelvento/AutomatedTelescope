"""
slew.py - Pico 2 (RP2350) slew controller for the Losmandy GM8 / 492 drive.

The Pico is a real-time executor with safety logic. The host decides what to
do (closed loop with plate solving); the Pico only runs timed button presses
and makes sure nothing stays pressed.

Protocol: line based text, '\n' terminated, over two serial links at the same time:
USB CDC (programming, bench work) and a hardware UART (the Pi, over short jumpers).
A reply goes back on the link the command came from. See README.md for the commands.

Safety summary
  * All outputs low at boot.
  * One motion at a time. Opposite channels are only ever closed together
    inside the SLEW sequence (enforced in _close()).
  * Hard maximum duration per command (config: max_ms).
  * Host keep-alive: while moving, every line received on the link that started
    the move counts as a keep-alive. If nothing arrives on that link for
    host_timeout_ms, outputs are released.
  * Hardware watchdog (2 s), fed once per main-loop pass. If the firmware
    hangs, the chip resets and the pins go back to inputs (the external
    pull-downs then open the transistors).
  * Release of all channels is ONE write to the SIO GPIO_OUT_CLR register.
"""

import sys
import time
import json
import gc
import machine
from machine import Pin

FW_VERSION = "0.2.0"

NUM_CH = 4
DIRS = "NSEW"
NUDGE_MIN_MS = 10
WDT_TIMEOUT_MS = 2000
BOOT_WINDOW_MS = 3000   # after boot, Ctrl-C works and the watchdog is not yet on
SPIN_US = 2000          # busy-wait the last 2 ms of any deadline for precision
BUSY_GAP_US = 20000     # gaps up to 20 ms are timed with a blocking busy-wait
MAX_LINE = 80
CONFIG_FILE = "config.json"

# Replaceable in tests
ticks_ms = time.ticks_ms
ticks_us = time.ticks_us
ticks_add = time.ticks_add
ticks_diff = time.ticks_diff

IDLE, NUDGE, GAP, SLEW = "idle", "nudge", "slew_gap", "slew"

DEFAULTS = {
    "pin_1": 2, "pin_2": 3, "pin_3": 4, "pin_4": 5,   # channel -> GPIO
    "map_N": 1, "map_S": 2, "map_E": 3, "map_W": 4,   # direction -> channel
    "pairs": "NS,EW",                                 # opposite pairs (one per axis)
    "gap_ms": 50,                                     # A-to-B gap in SLEW
    "max_ms": 60000,                                  # max duration of one command
    "host_timeout_ms": 2000,                          # 0 disables host-loss stop
    "uart_id": 0,                                     # hardware UART for the Pi link; -1 = off (applies after REBOOT)
    "uart_tx": 16, "uart_rx": 17,                      # GPIO of the Pico UART pins (applies after REBOOT)
    "uart_baud": 115200,                              # applies after REBOOT
}

LIMITS = {
    "pin_1": (0, 28), "pin_2": (0, 28), "pin_3": (0, 28), "pin_4": (0, 28),
    "map_N": (1, NUM_CH), "map_S": (1, NUM_CH), "map_E": (1, NUM_CH), "map_W": (1, NUM_CH),
    "gap_ms": (0, 5000),
    "max_ms": (1000, 300000),   # 300 s keeps us inside the ticks_us wrap window
    "uart_id": (-1, 1), "uart_tx": (0, 29), "uart_rx": (0, 29), "uart_baud": (9600, 921600),
}


class CmdError(Exception):
    def __init__(self, code, msg):
        Exception.__init__(self, msg)
        self.code = code
        self.msg = msg


# ---------------------------------------------------------------- config ----

def _norm_pairs(text):
    t = str(text).upper().replace(" ", "")
    groups = t.split(",")
    ok = len(groups) == 2 and all(len(g) == 2 and g[0] != g[1] for g in groups)
    if not ok or "".join(sorted(groups[0] + groups[1])) != "ENSW":
        raise ValueError("pairs must pair up N,S,E,W, e.g. NS,EW")
    return ",".join(groups)


def validate(key, value):
    """Return the normalised value for key, or raise ValueError."""
    if key not in DEFAULTS:
        raise ValueError("unknown key")
    if key == "pairs":
        return _norm_pairs(value)
    n = int(value)
    if key == "host_timeout_ms":
        if n != 0 and not (500 <= n <= 60000):
            raise ValueError("host_timeout_ms must be 0 or 500..60000")
        return n
    lo, hi = LIMITS[key]
    if n < lo or n > hi:
        raise ValueError("%s must be %d..%d" % (key, lo, hi))
    return n


def uart_pins_ok(cfg):
    pins = [cfg["pin_%d" % c] for c in range(1, NUM_CH + 1)]
    return (cfg["uart_tx"] != cfg["uart_rx"] and cfg["uart_tx"] not in pins
            and cfg["uart_rx"] not in pins)


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE) as f:
            data = json.load(f)
        for k in data:
            if k in DEFAULTS:
                try:
                    cfg[k] = validate(k, data[k])
                except (ValueError, TypeError):
                    pass
    except (OSError, ValueError):
        pass
    # Pins must be unique; otherwise fall back to the default pins.
    pins = [cfg["pin_%d" % c] for c in range(1, NUM_CH + 1)]
    if len(set(pins)) != NUM_CH:
        for c in range(1, NUM_CH + 1):
            cfg["pin_%d" % c] = DEFAULTS["pin_%d" % c]
    if not uart_pins_ok(cfg):
        cfg["uart_tx"], cfg["uart_rx"] = DEFAULTS["uart_tx"], DEFAULTS["uart_rx"]
        if not uart_pins_ok(cfg):
            cfg["uart_id"] = -1
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f)


# ------------------------------------------------------------ SIO release ----

def _sio_addrs():
    """(GPIO_OUT, GPIO_OUT_CLR) addresses for the chip we run on, or (None, None).
    The offsets differ between RP2040 and RP2350, so never assume."""
    m = getattr(sys.implementation, "_machine", "")
    if "RP2350" in m:
        return 0xD0000010, 0xD0000020
    if "RP2040" in m:
        return 0xD0000010, 0xD0000018
    return None, None


def _spin_until(deadline_us):
    while ticks_diff(deadline_us, ticks_us()) > 0:
        pass


def _int_arg(text, lo, hi, what):
    try:
        n = int(text)
    except ValueError:
        raise CmdError("BADARG", "%s must be an integer" % what)
    if n < lo or n > hi:
        raise CmdError("RANGE", "%s must be %d..%d" % (what, lo, hi))
    return n


# ------------------------------------------------------------ controller ----

class Controller:
    def __init__(self, out):
        self.out = out
        self.cfg = load_config()
        self.pins = {}
        self.gps = []
        self.mask = 0
        self.closed = []
        self.state = IDLE
        self.t_start = 0
        self.end_us = 0
        self.gap_end_us = 0
        self.hold_us = 0
        self.a_ch = 0
        self.b_ch = 0
        self.rel_fallbacks = 0
        self._sio_out, self._sio_clr = _sio_addrs()
        self.setup_pins()
        self.boot_ms = ticks_ms()
        self.last_host = {"usb": self.boot_ms, "uart": self.boot_ms}
        self.iface = "usb"           # link of the command being handled
        self.move_iface = "usb"      # link that started the running move
        self.uart_state = "off"      # off | ok | error (set by run())
        self.wdt_reset = 1 if machine.reset_cause() == machine.WDT_RESET else 0

    # -- helpers --
    def reply(self, text, iface=None):
        self.out(text, iface or self.iface)

    def setup_pins(self):
        for gp in self.gps:
            Pin(gp, Pin.IN)
        self.pins = {}
        self.gps = []
        self.mask = 0
        for ch in range(1, NUM_CH + 1):
            gp = self.cfg["pin_%d" % ch]
            pin = Pin(gp, Pin.OUT, value=0)
            self.pins[ch] = pin
            self.gps.append(gp)
            self.mask |= 1 << gp
        self.closed = []

    def release_all(self):
        """Open every channel with a single register write."""
        if self._sio_clr is not None:
            machine.mem32[self._sio_clr] = self.mask
            if machine.mem32[self._sio_out] & self.mask:
                self._fallback_release()
        else:
            self._fallback_release()
        self.closed = []

    def _fallback_release(self):
        self.rel_fallbacks += 1
        for pin in self.pins.values():
            pin.value(0)

    def _close(self, ch, allow_with=None):
        """Close one channel. Opposite channels may only be closed together
        when the caller says so (the SLEW sequence)."""
        others = [c for c in self.closed if c != ch]
        if others and others != [allow_with]:
            raise RuntimeError("refusing to close ch%d with %s closed" % (ch, others))
        self.pins[ch].value(1)
        if ch not in self.closed:
            self.closed.append(ch)

    def opposite(self, d):
        for g in self.cfg["pairs"].split(","):
            if d in g:
                return g[1] if g[0] == d else g[0]
        raise CmdError("NOCFG", "no opposite for %s" % d)

    def dir_of_channel(self, ch):
        for d in DIRS:
            if self.cfg["map_" + d] == ch:
                return d
        raise CmdError("NOCFG", "channel %d is not mapped to a direction" % ch)

    def resolve(self, tok):
        t = tok.upper()
        if t.isdigit():
            return _int_arg(t, 1, NUM_CH, "channel")
        if len(t) == 1 and t in DIRS:
            return self.cfg["map_" + t]
        raise CmdError("BADARG", "target must be N, S, E, W or a channel 1..%d" % NUM_CH)

    def check_config(self):
        maps = [self.cfg["map_" + d] for d in DIRS]
        if len(set(maps)) != len(maps):
            raise CmdError("NOCFG", "direction map is not one-to-one")

    def require_idle(self):
        if self.state != IDLE:
            raise CmdError("BUSY", "motion in progress")

    # -- motion --
    def start_nudge(self, ch, ms):
        gc.collect()
        self.move_iface = self.iface
        self._close(ch)
        self.t_start = ticks_us()
        self.end_us = ticks_add(self.t_start, ms * 1000)
        self.state = NUDGE

    def start_slew(self, a, b, gap_us, hold_us):
        gc.collect()
        self.move_iface = self.iface
        self.a_ch, self.b_ch, self.hold_us = a, b, hold_us
        self._close(a)
        self.t_start = ticks_us()
        if gap_us <= BUSY_GAP_US:
            gc.disable()
            try:
                _spin_until(ticks_add(self.t_start, gap_us))
                self._close(b, allow_with=a)
                self.end_us = ticks_add(ticks_us(), hold_us)
            finally:
                gc.enable()
            self.state = SLEW
        else:
            self.gap_end_us = ticks_add(self.t_start, gap_us)
            self.state = GAP

    def finish(self, reason):
        self.release_all()
        elapsed = ticks_diff(ticks_us(), self.t_start)
        self.state = IDLE
        self.out("DONE %s elapsed_us=%d" % (reason, elapsed), self.move_iface)

    def tick(self):
        """Call every main-loop pass."""
        if self.state == IDLE:
            return
        ht = self.cfg["host_timeout_ms"]
        if ht and ticks_diff(ticks_ms(), self.last_host[self.move_iface]) > ht:
            self.finish("HOSTLOST")
            return
        if self.state == GAP:
            if ticks_diff(self.gap_end_us, ticks_us()) < SPIN_US:
                _spin_until(self.gap_end_us)
                self._close(self.b_ch, allow_with=self.a_ch)
                self.end_us = ticks_add(ticks_us(), self.hold_us)
                self.state = SLEW
            return
        if ticks_diff(self.end_us, ticks_us()) < SPIN_US:
            _spin_until(self.end_us)
            self.finish("COMPLETE")

    # -- commands --
    def handle_line(self, line, iface="usb"):
        self.iface = iface
        self.last_host[iface] = ticks_ms()
        line = line.strip()
        if not line:
            return
        parts = line.split()
        cmd = parts[0].upper()
        try:
            if cmd == "STOP":
                if self.state != IDLE:
                    self.finish("STOPPED")      # releases first
                else:
                    self.release_all()
                self.reply("OK STOP")
            elif cmd == "PING":
                self.reply("OK PONG")
            elif cmd == "STATUS":
                self._cmd_status()
            elif cmd == "NUDGE":
                self._cmd_nudge(parts)
            elif cmd == "SLEW":
                self._cmd_slew(parts)
            elif cmd == "GET":
                self._cmd_get(parts)
            elif cmd == "SET":
                self._cmd_set(parts)
            elif cmd == "DEFAULTS":
                self.require_idle()
                self.cfg = dict(DEFAULTS)
                save_config(self.cfg)
                self.setup_pins()
                self.reply("OK DEFAULTS")
            elif cmd == "REBOOT":
                self.release_all()
                self.reply("OK REBOOT")
                time.sleep_ms(200)
                machine.reset()
            else:
                raise CmdError("BADCMD", "unknown command %s" % cmd)
        except CmdError as e:
            self.reply("ERR %s %s" % (e.code, e.msg))
        except OSError as e:
            self.reply("ERR FLASH %s" % e)
        except Exception as e:
            self.release_all()
            self.state = IDLE
            self.reply("ERR INTERNAL %s" % e)

    def _cmd_status(self):
        outputs = "".join("1" if c in self.closed else "0" for c in range(1, NUM_CH + 1))
        rem = 0
        if self.state in (NUDGE, SLEW):
            rem = max(0, ticks_diff(self.end_us, ticks_us()) // 1000)
        self.reply("OK fw=%s state=%s outputs=%s remaining_ms=%d uptime_ms=%d wdt_reset=%d release_fallbacks=%d link=%s uart=%s"
                   % (FW_VERSION, self.state, outputs, rem,
                      ticks_diff(ticks_ms(), self.boot_ms), self.wdt_reset,
                      self.rel_fallbacks, self.iface, self.uart_state))

    def _cmd_nudge(self, parts):
        if len(parts) != 3:
            raise CmdError("BADARG", "usage: NUDGE <dir|channel> <ms>")
        self.require_idle()
        self.check_config()
        ch = self.resolve(parts[1])
        ms = _int_arg(parts[2], NUDGE_MIN_MS, self.cfg["max_ms"], "ms")
        self.start_nudge(ch, ms)
        self.reply("OK NUDGE ch=%d ms=%d" % (ch, ms))

    def _cmd_slew(self, parts):
        if len(parts) not in (3, 4):
            raise CmdError("BADARG", "usage: SLEW <dir|channel> <ms> [gap_ms]")
        self.require_idle()
        self.check_config()
        a = self.resolve(parts[1])
        d = self.dir_of_channel(a)
        b = self.cfg["map_" + self.opposite(d)]
        if len(parts) == 4:
            gap = _int_arg(parts[3], 0, 5000, "gap_ms")
        else:
            gap = self.cfg["gap_ms"]
        max_ms = self.cfg["max_ms"]
        ms = _int_arg(parts[2], NUDGE_MIN_MS, max_ms, "ms")
        if gap + ms > max_ms:
            raise CmdError("RANGE", "gap_ms + ms must be <= %d" % max_ms)
        self.start_slew(a, b, gap * 1000, ms * 1000)
        self.reply("OK SLEW a=%d b=%d gap_ms=%d ms=%d" % (a, b, gap, ms))

    def _cmd_get(self, parts):
        if len(parts) == 2:
            if parts[1] not in DEFAULTS:
                raise CmdError("BADARG", "unknown key")
            keys = [parts[1]]
        elif len(parts) == 1:
            keys = sorted(DEFAULTS)
        else:
            raise CmdError("BADARG", "usage: GET [key]")
        self.reply("OK " + " ".join("%s=%s" % (k, self.cfg[k]) for k in keys))

    def _cmd_set(self, parts):
        if len(parts) != 3:
            raise CmdError("BADARG", "usage: SET <key> <value>")
        self.require_idle()
        key = parts[1]
        if key not in DEFAULTS:
            raise CmdError("BADARG", "unknown key")
        try:
            val = validate(key, parts[2])
        except ValueError as e:
            raise CmdError("RANGE", str(e))
        if key.startswith("pin_"):
            for ch in range(1, NUM_CH + 1):
                k = "pin_%d" % ch
                if k != key and self.cfg[k] == val:
                    raise CmdError("BADARG", "GPIO %d already used by channel %d" % (val, ch))
        if key.startswith("pin_") or key in ("uart_tx", "uart_rx"):
            trial = dict(self.cfg)
            trial[key] = val
            if not uart_pins_ok(trial):
                raise CmdError("BADARG", "UART pins must differ from each other and from the channel pins")
        if self.cfg[key] != val:
            self.cfg[key] = val
            save_config(self.cfg)
            if key.startswith("pin_"):
                self.setup_pins()
        note = " (applies after REBOOT)" if key.startswith("uart_") else ""
        self.reply("OK %s=%s%s" % (key, val, note))


# ------------------------------------------------------------ serial links ----

TOO_LONG = object()


class LineReader:
    """Collects characters into lines."""

    def __init__(self):
        self.buf = ""
        self.overflow = False

    def feed(self, c):
        """Returns None, a finished line (possibly empty), or TOO_LONG."""
        if c == "\n" or c == "\r":
            if self.overflow:
                self.overflow = False
                self.buf = ""
                return TOO_LONG
            line = self.buf
            self.buf = ""
            return line
        if len(self.buf) < MAX_LINE:
            self.buf += c
        else:
            self.overflow = True
        return None


class UsbLink:
    """USB CDC through stdin/stdout (the same port as the REPL)."""
    name = "usb"

    def __init__(self):
        import select
        self.poller = select.poll()
        self.poller.register(sys.stdin, select.POLLIN)

    def read(self):
        out = ""
        n = 0
        while n < 64 and self.poller.poll(0):
            c = sys.stdin.read(1)
            if not c:
                break
            out += c
            n += 1
        return out

    def write(self, text):
        sys.stdout.write(text + "\n")

    def flush(self):
        for _ in range(50):
            if not self.read():
                break


class UartLink:
    """Hardware UART to the Pi: 3.3 V, 8N1, a few cm of jumper wire."""
    name = "uart"

    def __init__(self, uart_id, tx, rx, baud):
        try:
            Pin(rx, Pin.IN, Pin.PULL_UP)   # keep the line idle-high while the Pi is off or booting
        except Exception:
            pass
        self.uart = machine.UART(uart_id, baudrate=baud, tx=Pin(tx), rx=Pin(rx),
                                 rxbuf=512, txbuf=512, timeout=0)

    def read(self):
        if not self.uart.any():
            return ""
        data = self.uart.read(64)
        if not data:
            return ""
        # keep printable ASCII and line ends; line noise is dropped here
        return "".join([chr(b) for b in data if b == 10 or b == 13 or 32 <= b < 127])

    def write(self, text):
        self.uart.write(text + "\n")

    def flush(self):
        for _ in range(50):
            if not self.read():
                break


_links = {}


def _out(text, iface):
    link = _links.get(iface)
    if link is None:
        return
    try:
        link.write(text)
    except OSError:
        pass


def _broadcast(text):
    for name in _links:
        _out(text, name)


def service(ctl, links, readers):
    """One pass over all links: read what has arrived, run complete lines."""
    for link in links:
        reader = readers[link.name]
        for c in link.read():
            res = reader.feed(c)
            if res is None:
                continue
            if res is TOO_LONG:
                ctl.reply("ERR BADARG line too long", link.name)
            else:
                ctl.handle_line(res, link.name)


# ------------------------------------------------------------- main loop ----

def run():
    ctl = Controller(_out)           # pins low as the very first thing
    links = [UsbLink()]
    cfg = ctl.cfg
    if cfg["uart_id"] >= 0:
        try:
            links.append(UartLink(cfg["uart_id"], cfg["uart_tx"], cfg["uart_rx"], cfg["uart_baud"]))
            ctl.uart_state = "ok"
        except Exception as e:
            ctl.uart_state = "error"
            print("WARN uart init failed: %s" % e)
    for lk in links:
        _links[lk.name] = lk
    readers = {lk.name: LineReader() for lk in links}

    time.sleep_ms(BOOT_WINDOW_MS)    # Ctrl-C / mpremote still works here
    wdt = machine.WDT(timeout=WDT_TIMEOUT_MS)
    for lk in links:
        lk.flush()                   # anything sent while booting is stale: never act on it
    now = ticks_ms()
    for name in ctl.last_host:
        ctl.last_host[name] = now
    _broadcast("READY slew-controller fw=%s" % FW_VERSION)

    try:
        while True:
            service(ctl, links, readers)
            ctl.tick()
            wdt.feed()
            time.sleep_us(200)
    except BaseException as e:
        ctl.release_all()
        if isinstance(e, KeyboardInterrupt):
            print("Interrupted: outputs released. The watchdog resets the board in ~2 s.")
            raise
        if hasattr(sys, "print_exception"):
            sys.print_exception(e)
        time.sleep_ms(200)
        machine.reset()
