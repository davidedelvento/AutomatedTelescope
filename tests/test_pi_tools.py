"""
Pi-side tools against fake astap_cli / gphoto2 / vcgencmd (tests/fakebin).

The fakes follow the documented contracts: the fake solver "sees" a 6000x4000
frame at 2.0 arcsec/px (true height 2.222 deg) and only succeeds when the FOV hint
is within 25% of the truth (or 0 = auto). Run: python3 tests/test_pi_tools.py
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PI = ROOT / "pi"
sys.path.insert(0, str(PI))
import optics  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="pitools_"))
ENV = dict(os.environ, PATH=str(ROOT / "tests" / "fakebin") + os.pathsep + os.environ["PATH"])
CONFIG = {
    "astap": {"path": "astap_cli", "timeout_s": 20},
    "camera": {"outdir": str(WORK / "cap"), "set_config": {"iso": "1600"}, "exposure_s": 1},
    "sensor": {"width_mm": 23.5, "height_mm": 15.6},
    "fov_basis": "height",
    "setups": {
        "close_450": {"focal_mm": 450},      # 11% too long -> inside the working window
        "lens_135": {"focal_mm": 135},       # 3x too short -> hint fails, auto succeeds
    },
}


def write_config(basis="height"):
    cfg = json.loads(json.dumps(CONFIG))
    cfg["fov_basis"] = basis
    (WORK / "slewcal.json").write_text(json.dumps(cfg, indent=2))


def run(*args):
    r = subprocess.run([sys.executable, str(PI / "solvetest.py"), *args], cwd=WORK, env=ENV,
                       capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def jpeg(path, w, h):
    sof = bytes([0xFF, 0xC0, 0, 17, 8]) + struct.pack(">HH", h, w) + bytes([3, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1])
    Path(path).write_bytes(b"\xff\xd8" + sof + b"\xff\xd9")


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("ok  - " + msg)


# --- optics: image sizes and scale maths
def test_optics():
    jpeg(WORK / "l.jpg", 6000, 4000)
    jpeg(WORK / "p.jpg", 4000, 6000)
    (WORK / "x.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", 1920, 1080))
    card = lambda k, v: ("%-8s= %20d" % (k, v)).ljust(80).encode()
    (WORK / "x.fits").write_bytes(((b"SIMPLE  =                    T".ljust(80) + card("NAXIS1", 3000) + card("NAXIS2", 2000)
                                    + b"END".ljust(80)).ljust(2880)))
    check(optics.image_size(WORK / "l.jpg") == (6000, 4000), "JPEG landscape size")
    check(optics.image_size(WORK / "p.jpg") == (4000, 6000), "JPEG portrait size")
    check(optics.image_size(WORK / "x.png") == (1920, 1080), "PNG size")
    check(optics.image_size(WORK / "x.fits") == (3000, 2000), "FITS size")
    a = optics.scale_arcsec_px(300, 23.5, 6000, 4000)
    b = optics.scale_arcsec_px(300, 23.5, 4000, 6000)
    check(abs(a - b) < 1e-9, "scale identical for landscape and portrait")
    check(abs(optics.focal_from_scale(a, 23.5, 4000, 6000) - 300) < 1e-6, "focal length round trip")


def test_sysmon():
    write_config()
    rc, out = run("sysmon")
    check(rc == 0 and "44.5" in out, "sysmon reads temperature")
    check("under-voltage" in out and "throttling" in out, "sysmon decodes throttle flags (0x50005)")


def test_solve_strategy():
    write_config()
    rc, out = run("shoot", "--setup", "close_450")
    check(rc == 0 and "SOLVED" in out, "capture + solve works")
    check(out.count("->") == 1, "nominal hint 11% off solves on the first attempt")
    check("stored" in out, "measured focal length stored after first solve")
    cfgfile = WORK / "slewcal.json"
    stored = json.loads(cfgfile.read_text())["setups"]["close_450"]["measured_focal_mm"]
    check(abs(stored - 404) < 3, "measured focal length is close to the truth (%.1f mm)" % stored)
    before = cfgfile.stat().st_mtime_ns
    rc, out = run("shoot", "--setup", "close_450")
    check("kept" in out and cfgfile.stat().st_mtime_ns == before, "unchanged measurement does not rewrite the config")
    rc, out = run("shoot", "--setup", "lens_135")
    check(rc == 0 and out.count("->") == 2 and "0.000 deg -> ok" in out, "hint 3x off fails, then ASTAP auto succeeds")


def first_image():
    return sorted((WORK / "cap").glob("*.jpg"))[0]


def test_fovtest_and_speedtest():
    img = first_image()
    write_config("height")
    rc, out = run("fovtest", str(img), "--setup", "close_450", "--timeout", "20")
    check(rc == 0 and "consistent" in out, "fovtest confirms the correct fov_basis")
    write_config("width")
    rc, out = run("fovtest", str(img), "--setup", "close_450", "--timeout", "20")
    check('"fov_basis": "height"' in out, "fovtest flags a wrong fov_basis and names the right one")
    write_config("height")
    rc, out = run("speedtest", str(img), "--setup", "close_450", "--repeat", "1")
    check(rc == 0 and out.count(" ok ") >= 5, "speedtest runs all downsample settings")


def test_failure_modes():
    write_config()
    rc, out = run("solve", str(WORK / "nonexistent.jpg"), "--fov", "2")
    check(rc == 2 and "error:" in out and "Traceback" not in out, "missing image gives a clean error, no traceback")
    rc, out = run("shoot", "--setup", "no_such_setup")
    check(rc == 2 and "unknown setup" in out, "unknown setup name gives a clean error")


if __name__ == "__main__":
    test_optics()
    test_sysmon()
    test_solve_strategy()
    test_fovtest_and_speedtest()
    test_failure_modes()
    print("ALL PI TOOL TESTS PASSED")
