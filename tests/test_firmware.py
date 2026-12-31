"""Firmware logic tests (pico/fw): fake RP2350, fake clock, fake UART, no hardware.
Run: python3 tests/test_firmware.py"""
import sys, time, types, os, tempfile, json
sys.dont_write_bytecode = True

# ---- fake clock -------------------------------------------------------
NOW = [0]
def ticks_us():
    v = NOW[0]; NOW[0] += 1; return v
time.ticks_us = ticks_us
time.ticks_ms = lambda: NOW[0] // 1000
time.ticks_add = lambda a, b: a + b
time.ticks_diff = lambda a, b: a - b
time.sleep_ms = lambda ms: None
time.sleep_us = lambda us: None

# ---- fake machine -----------------------------------------------------
LOG = []
OUT = [0]
class FakePin:
    OUT, IN = 1, 0
    PULL_UP = 2
    def __init__(self, gp, mode=None, pull=None, value=None):
        self.gp = gp
        if mode == FakePin.OUT and value is not None:
            self._set(value)
    def _set(self, v):
        if v: OUT[0] |= 1 << self.gp
        else: OUT[0] &= ~(1 << self.gp)
    def value(self, v=None):
        if v is None: return (OUT[0] >> self.gp) & 1
        self._set(v); LOG.append((NOW[0], "pin", self.gp, v))
class Mem:
    def __getitem__(self, a):
        assert a == 0xD0000010, hex(a)
        return OUT[0]
    def __setitem__(self, a, v):
        assert a == 0xD0000020, hex(a)   # RP2350 GPIO_OUT_CLR
        OUT[0] &= ~v; LOG.append((NOW[0], "CLR", v))
machine = types.ModuleType("machine")
machine.Pin = FakePin; machine.mem32 = Mem()
machine.reset_cause = lambda: 3; machine.WDT_RESET = 3
class FakeUART:
    instances = []
    def __init__(self, uart_id, baudrate=9600, tx=None, rx=None, rxbuf=0, txbuf=0, timeout=0):
        self.id, self.baud, self.tx_pin, self.rx_pin = uart_id, baudrate, tx, rx
        self.rx, self.tx = bytearray(), bytearray()
        FakeUART.instances.append(self)
    def any(self): return len(self.rx)
    def read(self, n):
        data = bytes(self.rx[:n]); del self.rx[:n]; return data or None
    def write(self, b): self.tx.extend(b.encode() if isinstance(b, str) else b)   # MicroPython accepts str
machine.UART = FakeUART
machine.reset = lambda: None
sys.modules["machine"] = machine
sys.implementation._machine = "Raspberry Pi Pico 2 with RP2350"

from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pico" / "fw"))
import slew
tmp = tempfile.mkdtemp()
slew.CONFIG_FILE = os.path.join(tmp, "config.json")

lines = []
ifaces = []
def new():
    LOG.clear(); OUT[0] = 0; NOW[0] = 1_000_000; lines.clear()
    ifaces.clear()
    return slew.Controller(lambda text, iface: (lines.append(text), ifaces.append(iface)))
def run_for(c, us, step=500):
    end = NOW[0] + us
    while NOW[0] < end:
        for k in c.last_host: c.last_host[k] = NOW[0] // 1000     # host keeps pinging
        c.tick(); NOW[0] += step
def mask(*chs):
    return sum(1 << (slew.DEFAULTS["pin_%d" % c]) for c in chs)

# 1. boot state
c = new()
assert OUT[0] == 0 and c.state == "idle"
c.handle_line("STATUS"); assert "wdt_reset=1" in lines[-1], lines[-1]

# 2. nudge
c = new()
c.handle_line("nudge E 1000")
assert lines[-1].startswith("OK NUDGE ch=3"), lines
assert OUT[0] == mask(3)
c.handle_line("NUDGE N 100"); assert "ERR BUSY" in lines[-1]
c.handle_line("SET gap_ms 5"); assert "ERR BUSY" in lines[-1]
run_for(c, 990_000); assert OUT[0] == mask(3) and c.state == "nudge"
run_for(c, 20_000)
assert OUT[0] == 0 and c.state == "idle", (OUT[0], c.state)
done = lines[-1]; assert done.startswith("DONE COMPLETE"), done
el = int(done.split("elapsed_us=")[1]); assert abs(el - 1_000_000) < 2000, el
assert [x for x in LOG if x[1] == "CLR"], "release must use the single CLR write"

# 3. slew with long gap (state machine path): A=N(1), B=S(2)
c = new()
c.handle_line("SLEW N 1500 50")
assert lines[-1].startswith("OK SLEW a=1 b=2"), lines
assert OUT[0] == mask(1) and c.state == "slew_gap"
run_for(c, 60_000); assert OUT[0] == mask(1, 2) and c.state == "slew", (OUT[0], c.state)
run_for(c, 1_500_000)
assert OUT[0] == 0 and lines[-1].startswith("DONE COMPLETE")
clr = [x for x in LOG if x[1] == "CLR"]
assert len(clr) == 1 and clr[0][2] == mask(1, 2, 3, 4)   # one write opens everything
pins_hi = [x for x in LOG if x[1] == "pin" and x[3] == 1]
gap = pins_hi[1][0] - pins_hi[0][0]; assert 49_000 <= gap <= 52_000, gap

# 4. slew with short gap (busy-wait path), gap 0 and 5 ms
for g in (0, 5):
    c = new(); c.handle_line("SLEW W 200 %d" % g)
    assert OUT[0] == mask(4, 3), (g, OUT[0])        # A=W(4), B=E(3)
    his = [x for x in LOG if x[1] == "pin" and x[3] == 1]
    d = his[1][0] - his[0][0]; assert g * 1000 <= d <= g * 1000 + 50, (g, d)
    run_for(c, 300_000); assert OUT[0] == 0 and c.state == "idle"

# 5. STOP mid slew
c = new(); c.handle_line("SLEW N 5000 20"); run_for(c, 100_000)
c.handle_line("STOP")
assert OUT[0] == 0 and c.state == "idle"
assert any("DONE STOPPED" in l for l in lines) and lines[-1] == "OK STOP"
c.handle_line("STOP"); assert lines[-1] == "OK STOP"   # idle STOP is fine

# 6. host loss
c = new(); c.handle_line("NUDGE N 30000")
for _ in range(30):                      # no keep-alive: do not refresh last_host
    NOW[0] += 100_000; c.tick()
assert OUT[0] == 0 and any("DONE HOSTLOST" in l for l in lines), lines

# 7. limits and bad input
c = new()
for bad, code in (("NUDGE N 61000", "RANGE"), ("NUDGE N 5", "RANGE"), ("NUDGE X 100", "BADARG"),
                  ("NUDGE 9 100", "RANGE"), ("NUDGE N", "BADARG"), ("SLEW N 59000 5000", "RANGE"),
                  ("FOO", "BADCMD"), ("SET max_ms 10", "RANGE"), ("SET pairs NN,SS", "RANGE"),
                  ("SET pin_1 3", "BADARG"), ("SET nope 1", "BADARG")):
    c.handle_line(bad); assert lines[-1].startswith("ERR " + code), (bad, lines[-1])
    assert OUT[0] == 0 and c.state == "idle"

# 8. invalid map blocks motion
c = new(); c.handle_line("SET map_S 1"); assert lines[-1].startswith("OK")
c.handle_line("NUDGE N 100"); assert lines[-1].startswith("ERR NOCFG") and OUT[0] == 0
c.handle_line("SET map_S 2")

# 9. opposite-channel invariant
c = new(); c._close(1)
try: c._close(2); raise SystemExit("invariant failed")
except RuntimeError: pass
c.release_all()

# 10. config persistence + pin change
c = new(); c.handle_line("SET gap_ms 120"); c.handle_line("SET pin_4 10")
assert lines[-1] == "OK pin_4=10"
c2 = new(); assert c2.cfg["gap_ms"] == 120 and c2.cfg["pin_4"] == 10
c2.handle_line("NUDGE 4 100"); assert OUT[0] == 1 << 10
c2.handle_line("STOP"); c2.handle_line("DEFAULTS")
c3 = new(); assert c3.cfg == slew.DEFAULTS

# 11. corrupt config file falls back to defaults
open(slew.CONFIG_FILE, "w").write("{not json")
c = new(); assert c.cfg == slew.DEFAULTS


# 13. replies go back on the link the command came from
c = new()
c.handle_line("PING", "uart"); assert (lines[-1], ifaces[-1]) == ("OK PONG", "uart")
c.handle_line("PING", "usb"); assert (lines[-1], ifaces[-1]) == ("OK PONG", "usb")
c.handle_line("STATUS", "uart"); assert "link=uart" in lines[-1] and "uart=off" in lines[-1], lines[-1]
c.handle_line("FOO", "uart"); assert (lines[-1][:8], ifaces[-1]) == ("ERR BADC", "uart")

# 14. DONE goes to the link that started the move; STOP from the other link works
c = new(); c.handle_line("NUDGE E 5000", "uart"); c.handle_line("STOP", "usb")
pairs = list(zip(lines, ifaces))
assert ("OK STOP", "usb") in pairs and OUT[0] == 0
done = [(l, i) for l, i in pairs if l.startswith("DONE")]
assert len(done) == 1 and done[0][0].startswith("DONE STOPPED") and done[0][1] == "uart", done
c = new(); c.handle_line("NUDGE E 100", "uart"); run_for(c, 200_000)
assert [i for l, i in zip(lines, ifaces) if l.startswith("DONE COMPLETE")] == ["uart"]

# 15. host-silence timer follows the link that started the move
c = new(); c.handle_line("NUDGE N 30000", "uart")
for _ in range(30):                      # chatter on the OTHER link must not keep it alive
    NOW[0] += 100_000; c.handle_line("PING", "usb"); c.tick()
assert OUT[0] == 0 and [i for l, i in zip(lines, ifaces) if l.startswith("DONE HOSTLOST")] == ["uart"]
c = new(); c.handle_line("NUDGE N 30000", "usb")
for _ in range(30):
    NOW[0] += 100_000; c.handle_line("PING", "uart"); c.tick()
assert OUT[0] == 0 and [i for l, i in zip(lines, ifaces) if l.startswith("DONE HOSTLOST")] == ["usb"]
c = new(); c.handle_line("NUDGE N 3000", "uart")                  # same link keeps it alive
for _ in range(20):
    NOW[0] += 100_000; c.handle_line("PING", "uart"); c.tick()
assert c.state == "nudge" and OUT[0] == mask(1)
c.handle_line("STOP", "uart")

# 16. UART configuration
c = new()
for bad, code in (("SET uart_tx 2", "BADARG"), ("SET uart_rx 16", "BADARG"), ("SET pin_1 16", "BADARG"),
                  ("SET uart_id 3", "RANGE"), ("SET uart_baud 100", "RANGE")):
    c.handle_line(bad); assert lines[-1].startswith("ERR " + code), (bad, lines[-1])
c.handle_line("SET uart_baud 230400"); assert lines[-1] == "OK uart_baud=230400 (applies after REBOOT)", lines[-1]
c.handle_line("SET uart_tx 12"); c.handle_line("SET uart_rx 13")
c2 = new(); assert (c2.cfg["uart_tx"], c2.cfg["uart_rx"], c2.cfg["uart_baud"]) == (12, 13, 230400)
c2.handle_line("DEFAULTS")
open(slew.CONFIG_FILE, "w").write(json.dumps({"uart_tx": 2, "uart_rx": 3}))          # clashes with channel pins
c = new(); assert (c.cfg["uart_tx"], c.cfg["uart_rx"], c.cfg["uart_id"]) == (16, 17, 0), c.cfg
open(slew.CONFIG_FILE, "w").write(json.dumps({"pin_1": 16}))                          # channel takes a UART default pin
c = new(); assert c.cfg["uart_id"] == -1
c.handle_line("DEFAULTS"); assert new().cfg == slew.DEFAULTS

# 17. LineReader, UartLink, service()
r = slew.LineReader()
got = [r.feed(ch) for ch in "PING\r\nPI"]
assert got.count("PING") == 1 and got.count("") == 1 and got[-1] is None
r = slew.LineReader()
res = [r.feed("x") for _ in range(slew.MAX_LINE + 5)] + [r.feed("\n")]
assert res[-1] is slew.TOO_LONG
assert [r.feed(ch) for ch in "OK\n"][-1] == "OK"
FakeUART.instances.clear()
u = slew.UartLink(0, 0, 1, 115200); f = u.uart
assert (f.id, f.baud) == (0, 115200)
f.rx += b"PING\x00\xff\x1b\r\n"; assert u.read() == "PING\r\n"
u.write("OK X"); assert bytes(f.tx) == b"OK X\n"
f.rx += b"stale"; u.flush(); assert u.read() == ""

class FakeLink:
    def __init__(self, name, chunks): self.name, self.chunks = name, list(chunks)
    def read(self): return self.chunks.pop(0) if self.chunks else ""
c = new()
links = [FakeLink("usb", ["PI", "NG\n"]), FakeLink("uart", ["STATUS\nPING\n"])]
readers = {l.name: slew.LineReader() for l in links}
slew.service(c, links, readers); slew.service(c, links, readers)
pairs = list(zip(lines, ifaces))
assert ("OK PONG", "usb") in pairs and ("OK PONG", "uart") in pairs, pairs
assert any(l.startswith("OK fw=0.2") and i == "uart" for l, i in pairs)
links = [FakeLink("uart", ["x" * (slew.MAX_LINE + 10) + "\n"])]
slew.service(c, links, {"uart": slew.LineReader()})
assert lines[-1].startswith("ERR BADARG line too long") and ifaces[-1] == "uart"

# 18. run(): UART comes up, boot-time data is discarded, READY and replies use the UART
class FakeWDT:
    n = 0
    def __init__(self, timeout): FakeWDT.timeout = timeout
    def feed(self):
        FakeWDT.n += 1
        u = FakeUART.instances[-1]
        if FakeWDT.n == 1: u.rx.extend(b"PING\n")
        if FakeWDT.n == 3: raise RuntimeError("stop the test loop")
class QuietUsb:
    name = "usb"
    def __init__(self): self.out = []
    def read(self): return ""
    def write(self, text): self.out.append(text)
    def flush(self): pass
machine.WDT = FakeWDT
real_usb, real_sleep_ms = slew.UsbLink, time.sleep_ms
slew.UsbLink = QuietUsb
time.sleep_ms = lambda ms: FakeUART.instances[-1].rx.extend(b"NUDGE 1 5000\n") if ms == slew.BOOT_WINDOW_MS else None
slew._links.clear(); FakeUART.instances.clear(); LOG.clear(); OUT[0] = 0; NOW[0] = 1_000_000
if os.path.exists(slew.CONFIG_FILE): os.remove(slew.CONFIG_FILE)
slew.run()
tx = bytes(FakeUART.instances[-1].tx)
assert tx.startswith(b"READY slew-controller fw=0.2.0\n"), tx
assert b"OK PONG\n" in tx, tx
assert FakeWDT.timeout == slew.WDT_TIMEOUT_MS
assert not [x for x in LOG if x[1] == "pin" and x[3] == 1] and OUT[0] == 0, "stale boot-time NUDGE must not run"
slew.UsbLink, time.sleep_ms = real_usb, real_sleep_ms
slew._links.clear()

# 12. wrong chip -> fallback release still works
slew._sio_addrs = lambda: (None, None)
c = new(); c.handle_line("NUDGE N 100"); c.handle_line("STOP")
assert OUT[0] == 0 and c.rel_fallbacks == 1
print("ALL TESTS PASSED")
