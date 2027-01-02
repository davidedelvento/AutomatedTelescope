#!/usr/bin/env python3
"""
solvetest.py - exercise camera, plate solver and Pi health monitor.

  solvetest.py info                          what is installed, camera detected, Pi health
  solvetest.py camera-info                   camera setting names/values (for set_config)
  solvetest.py sysmon [--watch]              Pi temperature / throttling
  solvetest.py solve FILE [--setup NAME | --fov DEG] [--radius R] [--ra H --dec D]
  solvetest.py shoot --setup NAME [--exp S]  capture one frame and solve it
  solvetest.py fovtest FILE --setup NAME     how wrong may the FOV hint be? (hinted solves)
  solvetest.py speedtest FILE --setup NAME   solve time and accuracy vs ASTAP downsample (-z 0..4)

Needs a config file: copy slewcal.example.json to slewcal.json and edit.
"""

import argparse
import shutil
import subprocess
import sys
import time

import camera
import optics
import solver
import sysmon


def hms(deg):
    h = (deg % 360.0) / 15.0
    return "%02dh%02dm%04.1fs" % (int(h), int(h % 1 * 60), (h * 60 % 1) * 60)


def dms(deg):
    s = "-" if deg < 0 else "+"
    a = abs(deg)
    return "%s%02d\u00b0%02d'%04.1f\"" % (s, int(a), int(a % 1 * 60), (a * 60 % 1) * 60)


def show(sol, size=None, sensor_w=None):
    if not sol.ok:
        print("NOT SOLVED: %s (%.1f s)" % (sol.error, sol.elapsed_s))
        return
    print("SOLVED in %.1f s" % sol.elapsed_s)
    print("  centre    RA %s  Dec %s   (%.4f, %.4f deg)" % (hms(sol.ra_deg), dms(sol.dec_deg), sol.ra_deg, sol.dec_deg))
    print("  scale     %.3f arcsec/px   rotation %.1f deg" % (sol.scale_arcsec_px, sol.rotation_deg))
    if size:
        f = optics.true_fov_deg(sol.scale_arcsec_px, *size)
        print("  true FOV  height %.3f  width %.3f  diagonal %.3f deg" % (f["height"], f["width"], f["diagonal"]))
        if sensor_w:
            print("  implied focal length %.0f mm (assuming a full-frame JPEG from a sensor %.1f mm on its long side)"
                  % (optics.focal_from_scale(sol.scale_arcsec_px, sensor_w, size[0], size[1]), sensor_w))


def cmd_info(cfg, a):
    for tool in ("gphoto2", cfg.get("astap", {}).get("path", "astap_cli"), "vcgencmd"):
        print("%-10s %s" % (tool, shutil.which(tool) or "NOT FOUND"))
    print(sysmon.summary(sysmon.read()))
    try:
        print("--- gphoto2 --auto-detect ---")
        print(camera.Camera(cfg).detect().strip())
    except camera.CameraError as e:
        print("camera: %s" % e)
    return 0


def cmd_camera_info(cfg, a):
    cam = camera.Camera(cfg)
    for name in ("imageformat", "iso", "shutterspeed", "capturetarget", "aperture"):
        print("=== %s ===" % name)
        print(cam.get_config(name))
    return 0


def cmd_sysmon(cfg, a):
    while True:
        print(sysmon.summary(sysmon.read()))
        if not a.watch:
            return 0
        time.sleep(5)


def _solve_args(cfg, a, image):
    size = optics.image_size(image)
    ra_h = a.ra if a.ra is not None else None
    if getattr(a, "setup", None):
        sol, attempts = solver.solve_with_setup(image, cfg, a.setup, ra_h=ra_h, dec_deg=a.dec,
                                                radius_deg=a.radius, learn=not a.no_learn)
        print("attempts: " + ", ".join("%.3f deg -> %s (%.1fs)" % (f, "ok" if ok else "fail", t)
                                       for f, ok, t in attempts))
    else:
        sol = solver.solve_cfg(image, cfg, fov_deg=a.fov or 0.0,
                               radius_deg=a.radius if a.radius is not None else (180.0 if ra_h is None else 10.0),
                               ra_h=ra_h, dec_deg=a.dec)
    show(sol, size, cfg.sensor()[0])
    return 0 if sol.ok else 1


def cmd_solve(cfg, a):
    return _solve_args(cfg, a, a.file)


def cmd_shoot(cfg, a):
    cam = camera.Camera(cfg)
    print("capturing ...")
    img = cam.capture(exposure_s=a.exp)
    print("saved %s" % img)
    return _solve_args(cfg, a, img)


def cmd_fovtest(cfg, a):
    size = optics.image_size(a.file)
    if not size:
        print("cannot read image size")
        return 2
    w, h = size
    sw, _ = cfg.sensor()
    basis = cfg.get("fov_basis", "height")
    setup = cfg.setup(a.setup)
    print("reference solve (auto scale, blind) ...")
    ref = solver.solve_cfg(a.file, cfg, fov_deg=0.0, radius_deg=180.0)
    if not ref.ok:
        nominal = optics.fov_hint_deg(optics.effective_focal(setup), sw, w, h, basis)
        print("  failed (%s); retrying with nominal hint %.3f deg" % (ref.error, nominal))
        ref = solver.solve_cfg(a.file, cfg, fov_deg=nominal, radius_deg=180.0)
    show(ref, size, sw)
    if not ref.ok:
        print("no reference solution, cannot run the test")
        return 1
    true = optics.true_fov_deg(ref.scale_arcsec_px, w, h)
    exact = true[basis]
    print("\nconfig fov_basis = %s -> exact hint would be %.3f deg" % (basis, exact))
    print("nominal focal %.0f mm would give a hint of %.3f deg (%+.0f%% vs exact)\n" % (
        setup["focal_mm"], optics.fov_hint_deg(setup["focal_mm"], sw, w, h, basis),
        (optics.fov_hint_deg(setup["focal_mm"], sw, w, h, basis) / exact - 1) * 100))
    factors = [float(x) for x in a.factors.split(",")]
    print("%-8s %-10s %-8s %s" % ("factor", "hint deg", "result", "time"))
    good = []
    for fct in factors:
        kw = dict(fov_deg=exact * fct)
        if a.hinted:
            kw.update(radius_deg=5.0, ra_h=ref.ra_deg / 15.0, dec_deg=ref.dec_deg)
        else:
            kw.update(radius_deg=180.0)
        s = solver.solve_cfg(a.file, cfg, timeout=a.timeout, **kw)
        if s.ok:
            good.append(fct)
        print("%-8.2f %-10.3f %-8s %.1f s%s" % (fct, exact * fct, "ok" if s.ok else "FAIL", s.elapsed_s,
                                                "" if s.ok else "  (%s)" % s.error))
    s = solver.solve_cfg(a.file, cfg, timeout=a.timeout, fov_deg=0.0, radius_deg=5.0 if a.hinted else 180.0,
                         **({"ra_h": ref.ra_deg / 15.0, "dec_deg": ref.dec_deg} if a.hinted else {}))
    print("%-8s %-10s %-8s %.1f s" % ("auto", "0", "ok" if s.ok else "FAIL", s.elapsed_s))
    print("\nTrue FOV of this image: height %.3f, width %.3f, diagonal %.3f deg." % (
        true["height"], true["width"], true["diagonal"]))
    if good:
        import math
        centre = math.sqrt(min(good) * max(good))          # geometric centre of the working window
        # what the hint would have to be, relative to the configured basis, for each possible basis
        ratios = {b: true[b] / exact for b in ("height", "width", "diagonal")}
        best = min(ratios, key=lambda b: abs(math.log(ratios[b] / centre)))
        print("Working window of hints: factors %.2f to %.2f (centre %.2f)." % (min(good), max(good), centre))
        print("That is closest to the image %s (ratio %.2f to the configured basis)." % (best, ratios[best]))
        if best != basis:
            print('=> set "fov_basis": "%s" in slewcal.json' % best)
        else:
            print("=> fov_basis = %s is consistent with these results." % basis)
    else:
        print("No hinted solve worked; cannot infer the basis (try --timeout 90 or --hinted).")
    return 0


def cmd_speedtest(cfg, a):
    size = optics.image_size(a.file)
    if not size:
        print("cannot read image size")
        return 2
    w, h = size
    sw, _ = cfg.sensor()
    setup = cfg.setup(a.setup)
    fov = optics.fov_hint_deg(optics.effective_focal(setup), sw, w, h, cfg.get("fov_basis", "height"))
    ac = cfg.get("astap", {})

    def run(z, **kw):
        return solver.solve(a.file, astap=ac.get("path", "astap_cli"), fov_deg=fov, downsample=z,
                            max_stars=ac.get("max_stars", 500), db=ac.get("db") or None,
                            db_path=ac.get("db_path") or None, timeout=a.timeout, **kw)

    print("FOV hint %.3f deg (focal %.0f mm), reference = downsample 0, blind search" % (
        fov, optics.effective_focal(setup)))
    ref = run(0, radius_deg=180.0)
    if not ref.ok:
        print("reference solve failed: %s" % ref.error)
        return 1
    print("reference: %.1f s, centre %.4f %.4f, scale %.3f\n" % (ref.elapsed_s, ref.ra_deg, ref.dec_deg, ref.scale_arcsec_px))
    print("%-4s %-4s %-8s %-8s %-18s %s" % ("-z", "run", "result", "time", "centre vs ref", "scale vs ref"))
    for z in (0, 1, 2, 3, 4):
        for n in range(a.repeat):
            s = run(z, radius_deg=5.0, ra_h=ref.ra_deg / 15.0, dec_deg=ref.dec_deg)
            if s.ok:
                e, nn = solver.offset_arcsec(ref, s)
                print("%-4d %-4d %-8s %-8s %-18s %+.2f%%" % (
                    z, n + 1, "ok", "%.1f s" % s.elapsed_s, "%.1f arcsec" % (e * e + nn * nn) ** 0.5,
                    (s.scale_arcsec_px / ref.scale_arcsec_px - 1) * 100))
            else:
                print("%-4d %-4d %-8s %-8s %s" % (z, n + 1, "FAIL", "%.1f s" % s.elapsed_s, s.error))
    print("\nPick the largest -z that still solves every time with a centre error well below "
          "the corrections you plan to make (arcminutes), then set astap.downsample in slewcal.json.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    sub.add_parser("camera-info")
    sm = sub.add_parser("sysmon")
    sm.add_argument("--watch", action="store_true")
    for name in ("solve", "shoot"):
        s = sub.add_parser(name)
        if name == "solve":
            s.add_argument("file")
        else:
            s.add_argument("--exp", type=float, help="exposure seconds (for the timeout only; set the shutter in config)")
        s.add_argument("--setup")
        s.add_argument("--fov", type=float, help="ASTAP -fov hint in degrees (without --setup)")
        s.add_argument("--radius", type=float)
        s.add_argument("--ra", type=float, help="hint RA in hours")
        s.add_argument("--dec", type=float, help="hint Dec in degrees")
        s.add_argument("--no-learn", action="store_true")
    st = sub.add_parser("speedtest")
    st.add_argument("file")
    st.add_argument("--setup", required=True)
    st.add_argument("--repeat", type=int, default=2)
    st.add_argument("--timeout", type=float, default=60.0)
    ft = sub.add_parser("fovtest")
    ft.add_argument("file")
    ft.add_argument("--setup", required=True)
    ft.add_argument("--hinted", action="store_true", help="use the reference position as hint (narrow search)")
    ft.add_argument("--factors", default="0.5,0.6,0.7,0.8,0.9,1.0,1.1,1.25,1.4,1.5,1.65,1.8,2.0")
    ft.add_argument("--timeout", type=float, default=40.0, help="seconds per test solve")
    a = ap.parse_args()
    try:
        cfg = optics.Config(a.config)
    except FileNotFoundError as e:
        sys.exit(str(e))
    try:
        return {"info": cmd_info, "camera-info": cmd_camera_info, "sysmon": cmd_sysmon,
                "solve": cmd_solve, "shoot": cmd_shoot, "fovtest": cmd_fovtest,
                "speedtest": cmd_speedtest}[a.cmd](cfg, a)
    except (camera.CameraError, KeyError, ValueError, OSError) as e:
        print("error: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
