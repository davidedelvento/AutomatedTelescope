"""
solver.py - plate solving through astap_cli, plus the strategy for solving
when the field of view is not known exactly.

Result contract (ASTAP): exit code 0 = solved, 1 = no solution, 2 = too few
stars, 16 = image file error, 32/33 = star database missing/unreadable.
The solution is read from the <base>.ini file that ASTAP writes with -o.
"""

import math
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import optics

EXIT_TEXT = {1: "no solution", 2: "not enough stars", 16: "image file error",
             32: "star database not found", 33: "star database read error"}

@dataclass
class Solution:
    ok: bool = False
    exit_code: int = -1
    elapsed_s: float = 0.0
    error: str = ""
    ra_deg: float = 0.0
    dec_deg: float = 0.0
    scale_arcsec_px: float = 0.0
    rotation_deg: float = 0.0
    ini: dict = field(default_factory=dict)
    cmd: list = field(default_factory=list)


def parse_ini(text):
    d = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            try:
                d[k] = float(v)
            except ValueError:
                d[k] = v
    return d


def _scale_from_ini(d):
    try:
        sx = math.hypot(d["CD1_1"], d["CD2_1"])
        sy = math.hypot(d["CD1_2"], d["CD2_2"])
        return (sx + sy) / 2.0 * 3600.0
    except (KeyError, TypeError):
        pass
    try:
        return abs(float(d["CDELT2"])) * 3600.0
    except (KeyError, TypeError, ValueError):
        return 0.0


def solve(image, astap="astap_cli", fov_deg=0.0, radius_deg=180.0, ra_h=None, dec_deg=None,
          downsample=0, max_stars=500, db=None, db_path=None, timeout=90.0, extra=()):
    """One ASTAP run. fov_deg=0 lets ASTAP work out the scale itself.
    ra_h/dec_deg (hours/degrees) give a pointing hint; radius_deg 180 = blind."""
    image = str(image)
    work = tempfile.mkdtemp(prefix="astap_")
    base = os.path.join(work, "solve")
    cmd = [astap, "-f", image, "-fov", "%.4f" % fov_deg, "-r", "%g" % radius_deg,
           "-z", str(downsample), "-s", str(max_stars), "-o", base]
    if ra_h is not None and dec_deg is not None:
        cmd += ["-ra", "%.5f" % ra_h, "-spd", "%.4f" % (dec_deg + 90.0)]
    if db:
        cmd += ["-D", db]
    if db_path:
        cmd += ["-d", os.path.expanduser(db_path)]
    cmd += list(extra)
    sol = Solution(cmd=cmd)
    t0 = time.monotonic()
    try:
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            sol.exit_code = p.returncode
        except subprocess.TimeoutExpired:
            sol.error = "timeout after %.0f s" % timeout
            return sol
        except FileNotFoundError:
            sol.error = "%s not found" % astap
            return sol
        finally:
            sol.elapsed_s = time.monotonic() - t0
        ini_path = None
        for cand in (base + ".ini", str(Path(image).with_suffix(".ini"))):
            if os.path.exists(cand):
                ini_path = cand
                break
        if ini_path:
            with open(ini_path, errors="replace") as f:
                sol.ini = parse_ini(f.read())
            if ini_path != base + ".ini":
                try:
                    os.remove(ini_path)
                except OSError:
                    pass
        solved = str(sol.ini.get("PLTSOLVD", "")).upper().startswith("T")
        if sol.exit_code == 0 and solved:
            sol.ok = True
            sol.ra_deg = float(sol.ini["CRVAL1"])
            sol.dec_deg = float(sol.ini["CRVAL2"])
            sol.scale_arcsec_px = _scale_from_ini(sol.ini)
            sol.rotation_deg = float(sol.ini.get("CROTA2", 0.0) or 0.0)
        else:
            sol.error = EXIT_TEXT.get(sol.exit_code, "exit code %s" % sol.exit_code)
            if sol.exit_code == 0 and not solved:
                sol.error = "ASTAP exit 0 but no PLTSOLVD=T in the .ini"
        return sol
    finally:
        shutil.rmtree(work, ignore_errors=True)


def solve_cfg(image, cfg, fov_deg=0.0, radius_deg=180.0, ra_h=None, dec_deg=None, timeout=None):
    a = cfg.get("astap", {})
    return solve(image, astap=a.get("path", "astap_cli"), fov_deg=fov_deg, radius_deg=radius_deg,
                 ra_h=ra_h, dec_deg=dec_deg, downsample=a.get("downsample", 0),
                 max_stars=a.get("max_stars", 500), db=a.get("db") or None,
                 db_path=a.get("db_path") or None,
                 timeout=float(timeout if timeout is not None else a.get("timeout_s", 90)))


def solve_with_setup(image, cfg, setup_name, ra_h=None, dec_deg=None, radius_deg=None,
                     learn=True, log=print):
    """Solve an image taken with a named optical setup.

    Order of attempts: measured focal length (if known), the nominal one, then
    ASTAP's own auto scale (-fov 0). Measured on a 24 MP frame: hints up to about
    -30%/+40% off still solve in ~6 s, while auto takes ~25 s and a failed hint
    7-36 s, so a merely inaccurate hint is much cheaper than none. Stops at the
    first success. On success the measured focal length is stored in the config (when
    `learn`), so the next solve starts with an exact scale.
    Returns (Solution, attempts) where attempts = [(fov_hint, ok, seconds), ...]."""
    setup = cfg.setup(setup_name)
    size = optics.image_size(image)
    if size is None:
        raise ValueError("cannot read image size of %s (use JPEG, PNG or FITS)" % image)
    w, h = size
    sw, _ = cfg.sensor()
    basis = cfg.get("fov_basis", "height")
    if radius_deg is None:
        radius_deg = 180.0 if ra_h is None else 10.0

    order = []                      # focal lengths in mm; None = ASTAP auto scale
    measured = setup.get("measured_focal_mm")
    if measured:
        order.append(float(measured))
    nominal = float(setup["focal_mm"])
    if not order or abs(nominal / order[0] - 1) > 0.02:
        order.append(nominal)
    order.append(None)

    attempts = []
    sol = Solution()
    for f in order:
        fov = 0.0 if f is None else optics.fov_hint_deg(f, sw, w, h, basis)
        log("  solving with fov hint %s ..." % ("auto" if f is None else "%.3f deg (f=%.0f mm)" % (fov, f)))
        sol = solve_cfg(image, cfg, fov_deg=fov, radius_deg=radius_deg, ra_h=ra_h, dec_deg=dec_deg)
        attempts.append((fov, sol.ok, sol.elapsed_s))
        if sol.ok:
            break
    if sol.ok and learn and sol.scale_arcsec_px > 0:
        measured_now = optics.focal_from_scale(sol.scale_arcsec_px, sw, w, h)
        stored = setup.get("measured_focal_mm")
        if not stored or abs(measured_now / float(stored) - 1) > 0.02:
            setup["measured_focal_mm"] = round(measured_now, 1)
            cfg.save()
            log("  measured effective focal length %.1f mm (nominal %.0f mm), stored" % (measured_now, nominal))
        else:
            log("  measured focal length %.1f mm (stored value %.1f mm kept)" % (measured_now, float(stored)))
    return sol, attempts


def offset_arcsec(a, b):
    """Pointing change from solution a to b as (d_east, d_north) in arcseconds."""
    dra = (b.ra_deg - a.ra_deg + 180.0) % 360.0 - 180.0
    d_east = dra * math.cos(math.radians((a.dec_deg + b.dec_deg) / 2.0)) * 3600.0
    d_north = (b.dec_deg - a.dec_deg) * 3600.0
    return d_east, d_north
