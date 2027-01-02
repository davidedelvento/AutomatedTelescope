"""Simulated mount + camera + solver: calibrate, goto, image."""
import math, sys, tempfile, types, builtins
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pi"))
import autorun, optics, solver

SKY = {"ra": 80.0, "dec": 10.0}
WIRE = {1: "W", 2: "E", 3: "S", 4: "N"}          # what each channel really does

class Mount:
    def command(self, line):
        return {"GET gap_ms": "OK gap_ms=50", "GET max_ms": "OK max_ms=60000"}.get(line, "OK")
    def move(self, line, s):
        kind, ch, ms = line.split()
        d, t = WIRE[int(ch)], int(ms) / 1000.0
        a = 60 * t if kind == "NUDGE" else 60 * .05 + 240 * t
        a = a * .93 / 3600
        SKY["ra"] = (SKY["ra"] + {"E": a, "W": -a}.get(d, 0)) % 360
        SKY["dec"] += {"N": a, "S": -a}.get(d, 0)
        return "OK", "DONE COMPLETE"

class Cam:
    set_config = {"imagequality": "NEF+Fine"}
    def __init__(self, d): self.outdir = Path(d)
    def get_config(self, n): return "Current: 25%"
    def capture(self, name):
        SKY["dec"] += 15 / 3600                   # drift per frame
        q = self.set_config["imagequality"]
        exts = [e for e, k in ((".jpg", "Fine"), (".nef", "NEF")) if k in q]
        for ext in exts: (self.outdir / (name + ext)).write_bytes(b"x")
        return self.outdir / (name + exts[0])

def solve(img, *a, **k):
    return solver.Solution(ok=True, ra_deg=SKY["ra"], dec_deg=SKY["dec"], scale_arcsec_px=1.0), []

solver.solve_with_setup = solve
d = tempfile.mkdtemp()
cfg = types.SimpleNamespace(data={"camera": {"nav_config": {"imagequality": "JPEG Fine"}, "raw_config": {"imagequality": "NEF (Raw)"}}}, save=lambda: None, setup=lambda n: {"focal_mm": 714}, sensor=lambda: (23.5, 15.6))
args = types.SimpleNamespace(nudge_ms=4000, slew_ms=4000, disk_warn=0, disk_stop=-1, battery_warn=30,
                             max_leg=10.0, drift=3.0, tol=None, retries=10, status_every=20)
rig = autorun.Rig(cfg, "x", Cam(d), Mount(), args)
cal = rig.calibrate()
assert cal["map"] == {"W": 1, "E": 2, "S": 3, "N": 4}, cal["map"]
rig.set_tolerances(); args.tol = args.drift = 3.0
target = (40.0, -15.0)
sol = rig.goto(cal, rig.where(), *target, 180)
assert rig.plan(cal, sol, *target)[1] <= 180
rig.image(cal, *target, 120)
assert len(list(Path(d).glob("*.nef"))) == 120 and not list(Path(d).glob("*.jpg"))
assert autorun.parse_angle("-00 30 00") == -0.5
assert autorun.target_prefix(" Andromeda galaxy ", 0, 0) == "Andromeda_galaxy"
assert autorun.target_prefix("", 83.82, -5.39) == "RA05h35m_Dec-05d23m"
rig.prefix = "M31"; first = rig.shoot(); second = rig.shoot()
assert (first.stem, second.stem) == ("M31_0001", "M31_0002")
print("ALL PASS")
