"""Firmware logic tests: fake RP2350, fake clock, no hardware. Run: python3 tests/test_firmware.py"""
import sys, time, types, os, tempfile, json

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
    def __init__(self, gp, mode=None, value=None):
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
machine.reset = lambda: None
sys.modules["machine"] = machine
sys.implementation._machine = "Raspberry Pi Pico 2 with RP2350"

from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pico" / "pico_fw_v0.1"))
import slew
tmp = tempfile.mkdtemp()
slew.CONFIG_FILE = os.path.join(tmp, "config.json")

lines = []
def new():
    LOG.clear(); OUT[0] = 0; NOW[0] = 1_000_000; lines.clear()
    return slew.Controller(lines.append)
def run_for(c, us, step=500):
    end = NOW[0] + us
    while NOW[0] < end:
        c.last_host = NOW[0] // 1000     # host keeps pinging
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

# 12. wrong chip -> fallback release still works
slew._sio_addrs = lambda: (None, None)
c = new(); c.handle_line("NUDGE N 100"); c.handle_line("STOP")
assert OUT[0] == 0 and c.rel_fallbacks == 1
print("ALL TESTS PASSED")
