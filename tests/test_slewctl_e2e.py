"""End to end: slewctl.py talking to the real firmware logic over a pty. Needs pyserial. Run: python3 tests/test_slewctl_e2e.py"""
try:
    import serial  # noqa: F401
except ImportError:
    raise SystemExit("SKIP: pyserial not installed")
import sys, time, types, os, pty, threading, tempfile, subprocess
sys.dont_write_bytecode = True
t0 = time.monotonic()
time.ticks_us = lambda: int((time.monotonic() - t0) * 1e6)
time.ticks_ms = lambda: int((time.monotonic() - t0) * 1e3)
time.ticks_add = lambda a, b: a + b
time.ticks_diff = lambda a, b: a - b
time.sleep_ms = lambda ms: None
OUT = [0]
class P:
    OUT, IN = 1, 0
    def __init__(s, gp, mode=None, value=None):
        s.gp = gp
        if value is not None: s.value(value)
    def value(s, v=None):
        if v is None: return (OUT[0] >> s.gp) & 1
        OUT[0] = (OUT[0] | 1 << s.gp) if v else (OUT[0] & ~(1 << s.gp))
class M:
    def __getitem__(s, a): return OUT[0]
    def __setitem__(s, a, v): OUT[0] &= ~v
m = types.ModuleType("machine"); m.Pin = P; m.mem32 = M(); m.reset_cause = lambda: 1
m.WDT_RESET = 3; m.reset = lambda: None; sys.modules["machine"] = m
sys.implementation._machine = "Pico 2 with RP2350"
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pico" / "fw"))
import slew
slew.CONFIG_FILE = os.path.join(tempfile.mkdtemp(), "c.json")

master, slave = pty.openpty()
ptyname = os.ttyname(slave)
ctl = slew.Controller(lambda s, iface: os.write(master, (s + "\n").encode()))
stop = False
def loop():
    buf = b""
    while not stop:
        import select
        if select.select([master], [], [], 0.0005)[0]:
            buf += os.read(master, 256)
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                ctl.handle_line(line.decode())
        ctl.tick()
threading.Thread(target=loop, daemon=True).start()

def cli(*a):
    r = subprocess.run([sys.executable, str(ROOT / "pico" / "fw" / "slewctl.py"), "-p", ptyname, *a],
                       capture_output=True, text=True, timeout=20)
    return r.returncode, r.stdout.strip()

print(cli("ping"))
print(cli("status"))
print(cli("get", "gap_ms"))
print(cli("set", "gap_ms", "30"))
t = time.monotonic(); rc, out = cli("nudge", "E", "700"); print(rc, out, "(%.2fs)" % (time.monotonic() - t))
assert "DONE COMPLETE" in out and OUT[0] == 0
rc, out = cli("slew", "N", "800", "10"); print(rc, out); assert "DONE COMPLETE" in out and OUT[0] == 0
rc, out = cli("slew", "N", "3000", "10", "--no-wait"); print(rc, out)   # host exits; keep-alive stops
time.sleep(2.6); print(cli("status")); assert OUT[0] == 0, "host loss must release"
print(cli("nudge", "X", "10"))
stop = True
print("E2E OK")
