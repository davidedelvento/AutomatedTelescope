#!/usr/bin/env python3
"""
autorun.py - autocalibrate, go to a target by plate solving, then image.

    python3 autorun.py --setup refractor_102_f7 [--skip-cal] [-p /dev/ttyACM0]

Run from pi/. Ctrl-C stops the mount. There are NO horizon, pier or tripod
limits: watch the mount while it slews.
"""
import argparse
import json
import math
import re
import shutil
import sys
import time
from pathlib import Path

import optics
import solver
from camera import Camera, CameraError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pico" / "fw"))

SIDEREAL = 15.04                     # arcsec/s
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}


class Abort(Exception):
    pass


def wrap(deg):
    return (deg + 180.0) % 360.0 - 180.0


def notify(level, msg):
    if level == "LOUD":
        print("\a\n%s\n!!! WARNING: %s\n%s\n" % ("!" * 70, msg, "!" * 70))
    else:
        print("%s %s: %s" % (time.strftime("%H:%M:%S"), level, msg))


class Rig:
    def __init__(self, cfg, setup, cam, mount, a):
        self.cfg, self.setup, self.cam, self.mount, self.a = cfg, setup, cam, mount, a
        self.problem = cam.outdir / "problem"
        self.prefix = "pointing"
        self.disk_warned = False
        self.solve_s = 15.0
        self.last = self.last_sol = None
        c = cfg.data.get("camera", {})
        self.base = dict(cam.set_config)
        # extra camera settings per kind of frame, on top of set_config
        self.modes = {"solve": {}, "nav": c.get("nav_config", {}), "raw": c.get("raw_config", {})}

    # ---- health ----
    def check_disk(self):
        self.cam.outdir.mkdir(parents=True, exist_ok=True)
        u = shutil.disk_usage(self.cam.outdir)
        free = 100.0 * u.free / u.total
        if free <= self.a.disk_stop:
            raise Abort("disk only %.0f%% free: not taking any more pictures" % free)
        if free < self.a.disk_warn and not self.disk_warned:
            notify("LOUD", "disk space low: %.0f%% free" % free)
            self.disk_warned = True

    def status(self):
        u = shutil.disk_usage(self.cam.outdir)
        try:
            m = re.search(r"Current:\s*(\S+)", self.cam.get_config("batterylevel"))
        except CameraError:
            m = None
        try:
            temp = "%.0f C" % (int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000)
        except (OSError, ValueError):
            temp = "unknown"
        notify("INFO", "battery %s, disk %.0f%% free (%.1f GB), Pi %s" % (
            m.group(1) if m else "unknown", 100.0 * u.free / u.total, u.free / 1e9, temp))

    def fov_arcmin(self):
        """Short side of the field of view."""
        f = optics.effective_focal(self.cfg.setup(self.setup))
        return math.degrees(2 * math.atan(self.cfg.sensor()[1] / 2 / f)) * 60

    def set_tolerances(self):
        auto = 0.05 * self.fov_arcmin()
        self.a.tol = self.a.tol or auto
        self.a.drift = self.a.drift or auto
        notify("INFO", "field %.0f arcmin: goto tolerance %.1f, recentre beyond %.1f arcmin" % (
            self.fov_arcmin(), self.a.tol, self.a.drift))

    def check_battery(self):
        try:
            m = re.search(r"Current:\s*(\d+)", self.cam.get_config("batterylevel"))
        except CameraError as e:
            return notify("WARN", "cannot read battery: %s" % e)
        if not m:
            return notify("WARN", "cannot read battery level")
        if int(m.group(1)) < self.a.battery_warn:
            notify("LOUD", "camera battery at %s%%" % m.group(1))

    def check_settings(self):
        """A value that is not an exact choice can be read as a list index."""
        pairs = list(self.base.items())
        for extra in self.modes.values():
            for k in extra:
                if k not in self.base:
                    raise Abort("%r is in nav_config/raw_config, so set_config needs it too" % k)
            pairs += extra.items()
        for k, v in pairs:
            out = self.cam.get_config(k)
            choices = [c.strip() for c in re.findall(r"^Choice: \d+ (.*)$", out, re.M)]
            if choices and str(v) not in choices:
                notify("LOUD", "camera %s=%r is not one of its choices: %s" % (k, v, ", ".join(choices)))
                if input("Continue anyway? [y/N] ").lower() != "y":
                    raise Abort("fix camera.set_config in slewcal.json")

    # ---- camera ----
    def next_name(self):
        """prefix_NNNN, one past the highest number already on disk (never overwrite)."""
        pat = re.compile(re.escape(self.prefix) + r"_(\d+)\.")
        used = [int(m.group(1)) for d in (self.cam.outdir, self.problem) if d.is_dir()
                for f in d.iterdir() for m in [pat.match(f.name)] if m]
        return "%s_%04d" % (self.prefix, max(used, default=0) + 1)

    def shoot(self, mode="nav"):
        """Take one frame of a kind: "nav", "solve" or "raw" (not to be solved)."""
        self.cam.set_config = dict(self.base, **self.modes[mode])
        self.check_disk()
        name = self.next_name()
        for attempt in (1, 2, 3):
            try:
                img = self.cam.capture(name)
                break
            except CameraError as e:
                notify("WARN", "capture attempt %d: %s" % (attempt, e))
                if attempt == 3:
                    raise Abort("camera keeps failing")
                time.sleep(3)
        if mode != "solve" and self.modes[mode]:
            return img                      # settings chosen by the user for this kind
        if img.suffix.lower() not in (".jpg", ".jpeg"):
            raise Abort("no JPEG downloaded (%s): set the camera to NEF+JPEG" % img.name)
        if not img.with_suffix(".nef").exists() and not img.with_suffix(".NEF").exists():
            notify("WARN", "no NEF for %s: set the camera to NEF+JPEG (JPEG kept)" % img.name)
        return img

    def discard(self, img, throwaway=False):
        """Delete a JPEG, but only if its NEF is there or it was never meant to be kept."""
        has_raw = img.with_suffix(".nef").exists() or img.with_suffix(".NEF").exists()
        if (has_raw or throwaway) and img.suffix.lower() in (".jpg", ".jpeg"):
            img.unlink(missing_ok=True)

    def keep_problem(self, img, why):
        self.problem.mkdir(exist_ok=True)
        shutil.move(str(img), str(self.problem / img.name))
        notify("WARN", "%s: %s (moved to %s)" % (img.name, why, self.problem))

    def log(self, **kw):
        kw["utc"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        with open(self.cam.outdir / "solves.jsonl", "a") as f:
            f.write(json.dumps(kw) + "\n")

    def solve(self, img, hint=None, throwaway=False):
        t0 = time.monotonic()
        stored = self.cfg.setup(self.setup).get("measured_focal_mm")
        sol, _ = solver.solve_with_setup(
            img, self.cfg, self.setup, ra_h=hint[0] / 15.0 if hint else None,
            dec_deg=hint[1] if hint else None, log=lambda *_: None)
        self.solve_s = time.monotonic() - t0
        why = None if sol.ok else sol.error
        if sol.ok and stored:
            w, h = optics.image_size(img)
            f = optics.focal_from_scale(sol.scale_arcsec_px, self.cfg.sensor()[0], w, h)
            if abs(f / float(stored) - 1) > 0.03:
                why = "implausible scale (f=%.0f mm, expected %.0f)" % (f, stored)
        self.log(image=img.name, ok=not why, ra=sol.ra_deg, dec=sol.dec_deg,
                 scale=sol.scale_arcsec_px, seconds=round(self.solve_s, 1), error=why)
        if why:
            self.keep_problem(img, why)
            return None
        self.discard(img, throwaway)
        return sol

    def where(self, hint=None, tries=3):
        hint = hint or self.last
        for _ in range(tries):
            t0 = time.monotonic()
            sol = self.solve(self.shoot(), hint, throwaway=bool(self.modes["nav"]))
            if sol:
                self.solve_s = time.monotonic() - t0      # capture + solve
                self.last, self.last_sol = (sol.ra_deg, sol.dec_deg), sol
                notify("INFO", "at RA %.4f h  Dec %+.3f deg" % (sol.ra_deg / 15, sol.dec_deg))
                return sol
            hint = None                                    # retry blind
        raise Abort("cannot plate solve (%d tries); mount not moved" % tries)

    # ---- mount ----
    def command(self, line):
        r = self.mount.command(line)
        if not r.startswith("OK"):
            raise Abort("Pico refused %r: %s" % (line, r))
        return r

    def move(self, kind, target, ms):
        extra = self.gap_ms if kind == "SLEW" else 0
        r, done = self.mount.move("%s %s %d" % (kind, target, ms), (ms + extra) / 1000.0)
        if not r.startswith("OK") or not done or "COMPLETE" not in done:
            raise Abort("move failed: %s %s" % (r, done))

    def read_limits(self):
        self.gap_ms = int(self.command("GET gap_ms").split("=")[1])
        self.max_ms = int(self.command("GET max_ms").split("=")[1])

    def set_map(self, dmap):
        for d, ch in dmap.items():
            self.command("SET map_%s %d" % (d, ch))
        self.command("SET pairs NS,EW")

    # ---- calibration ----
    def measure(self, kind, ch, ms):
        if kind == "NUDGE":
            # preload in the same direction so backlash is not part of the measurement
            self.move("NUDGE", ch, min(ms, 1500))
            a = self.where()
        else:
            a = self.last_sol
        self.move(kind, ch, ms)
        b = self.where((a.ra_deg, a.dec_deg))
        if max(abs(a.dec_deg), abs(b.dec_deg)) > 70:
            raise Abort("too close to the pole to calibrate: point at Dec between -30 and +50")
        d_e, d_n = solver.offset_arcsec(a, b)
        dra = wrap(b.ra_deg - a.ra_deg) * 3600.0
        dist = math.hypot(d_e, d_n)
        notify("INFO", "%s ch%d %d ms: east %+.0f\", north %+.0f\"" % (kind, ch, ms, d_e, d_n))
        if dist < 30:
            raise Abort("ch%d %s barely moved (%.0f\"): check wiring, clutches, drive" % (ch, kind, dist))
        return d_e, d_n, dra, b.dec_deg - a.dec_deg

    def calibrate(self):
        self.prefix = "cal"
        self.read_limits()
        dmap, nudge = {}, {}
        for ch in (1, 2, 3, 4):
            d_e, d_n, dra, ddec = self.measure("NUDGE", ch, self.a.nudge_ms)
            if abs(d_e) > abs(d_n):
                d, rate = ("E" if d_e > 0 else "W"), abs(dra)
            else:
                d, rate = ("N" if d_n > 0 else "S"), abs(ddec) * 3600.0
            if d in dmap:
                raise Abort("channels %d and %d both move %s: calibration inconsistent" % (dmap[d], ch, d))
            dmap[d] = ch
            nudge[d] = rate / (self.a.nudge_ms / 1000.0)
        self.set_map(dmap)                                 # SLEW needs the right opposites
        slew = {}
        for d, ch in sorted(dmap.items(), key=lambda x: x[1]):
            d_e, d_n, dra, ddec = self.measure("SLEW", ch, self.a.slew_ms)
            moved = dra if d in "EW" else ddec * 3600.0
            if (moved > 0) != (d in "EN"):
                raise Abort("slew on ch%d went the opposite way to its nudge" % ch)
            rate = (abs(moved) - nudge[d] * self.gap_ms / 1000.0) / (self.a.slew_ms / 1000.0)
            slew[d] = max(rate, 1.0)
        for d in "NSEW":
            notify("INFO", "%s = ch%d  nudge %.0f\"/s (%.1fx)  slew %.0f\"/s (%.1fx)" % (
                d, dmap[d], nudge[d], nudge[d] / SIDEREAL, slew[d], slew[d] / SIDEREAL))
        if min(nudge.values()) < 2 * SIDEREAL * 0.9:
            notify("LOUD", "nudge is slower than 2x sidereal: check the drive speed switch")
        if any(slew[d] < 1.5 * nudge[d] for d in slew):
            notify("LOUD", "slew is hardly faster than nudge: check the A-to-B gap / drive")
        cal = {"map": dmap, "nudge": nudge, "slew": slew}
        self.cfg.data.setdefault("calibration", {})[self.setup] = cal
        self.cfg.save()
        return cal

    # ---- pointing ----
    def plan(self, cal, sol, ra, dec):
        """[(direction, axis distance in arcsec)] and the sky error in arcsec."""
        dra = wrap(ra - sol.ra_deg) * 3600.0
        ddec = (dec - sol.dec_deg) * 3600.0
        err = math.hypot(dra * math.cos(math.radians(dec)), ddec)
        return [("E" if dra > 0 else "W", abs(dra)), ("N" if ddec > 0 else "S", abs(ddec))], err

    def leg(self, cal, d, dist):
        """(kind, ms, seconds) for one move towards an axis distance."""
        nr, sr = cal["nudge"][d], cal["slew"][d]
        gap = self.gap_ms / 1000.0
        dist = min(dist, self.a.max_leg * 3600.0)
        if dist > nr * 4:
            ms = int(max((dist - nr * gap) / sr, 0.1) * 1000)
            ms = min(ms, self.max_ms - self.gap_ms)
            return "SLEW", ms, ms / 1000.0 + gap
        ms = min(int(dist / nr * 1000), self.max_ms)
        return "NUDGE", ms, ms / 1000.0

    def estimate(self, cal, moves):
        secs, legs = 0.0, 0
        for d, dist in moves:
            n = max(1, math.ceil(dist / (self.a.max_leg * 3600.0)))
            secs += n * self.leg(cal, d, dist / n)[2]
            legs = max(legs, n)
        return secs + (legs + 3) * self.solve_s

    def goto(self, cal, sol, ra, dec, tol_arcsec, imaging=False):
        best, stall = None, 0
        while True:
            moves, err = self.plan(cal, sol, ra, dec)
            if err <= tol_arcsec:
                return sol
            notify("INFO", "%.1f arcmin to go" % (err / 60))
            stall = stall + 1 if best is not None and err > 0.9 * best else 0
            best = err if best is None else min(best, err)
            if stall >= self.a.retries:
                msg = "not converging, %.1f arcmin left" % (err / 60)
                if imaging or err / 60 <= 0.25 * self.fov_arcmin():
                    notify("LOUD", msg + ": carrying on")
                    return sol
                raise Abort(msg + "; mount stopped")
            for d, dist in moves:
                if dist * (math.cos(math.radians(dec)) if d in "EW" else 1) > tol_arcsec / 2:
                    kind, ms, _ = self.leg(cal, d, dist)
                    if ms >= 10:
                        self.move(kind, cal["map"][d], ms)
            sol = self.where((sol.ra_deg, sol.dec_deg))

    # ---- imaging ----
    def image(self, cal, ra, dec, n):
        every, good, bad = 10, 0, None       # bisection on the solve interval
        since, fails, sol_hint = 0, 0, (ra, dec)
        for i in range(1, n + 1):
            since += 1
            solving = since >= every or i == n
            t0 = time.monotonic()
            img = self.shoot("solve" if solving else "raw")
            notify("INFO", "frame %d/%d (%.1f s)" % (i, n, time.monotonic() - t0))
            if i % self.a.status_every == 0:
                self.status()
            if i % 10 == 0:
                self.check_battery()
            if not solving:
                self.discard(img)
                continue
            sol = self.solve(img, sol_hint)
            if not sol:
                fails += 1
                if fails >= 5:
                    raise Abort("5 failed solves in a row (cloud? obstruction?)")
                since = every                # solve the very next frame
                continue
            fails, since = 0, 0
            err = self.plan(cal, sol, ra, dec)[1]
            if err > 2 * 3600:
                notify("LOUD", "solution is %.1f deg off target: not moving" % (err / 3600))
                since = every
                fails += 1
                if fails >= 5:
                    raise Abort("pointing is lost")
                continue
            if err > self.a.drift * 60:
                bad = every
                good = good if good < bad else 0
                every = max(1, (good + bad) // 2)
                notify("INFO", "drifted %.1f arcmin: recentring" % (err / 60))
                if i < n:
                    sol = self.goto(cal, sol, ra, dec, self.a.drift * 30, imaging=True)
            elif err < self.a.drift * 30:
                good = every
                if bad is not None and bad - good <= 1:
                    bad = None
                every = min(40, every * 2 if bad is None else (good + bad) // 2)
            notify("INFO", "error %.1f arcmin, next solve in %d frames" % (err / 60, every))
            sol_hint = (sol.ra_deg, sol.dec_deg)


def parse_angle(text):
    """'5 35 17', '-05:23:28' or '5.588' -> float (same unit as the first field)."""
    parts = [p for p in re.split(r"[:\shmsd°'\"]+", text.strip()) if p]
    if not 1 <= len(parts) <= 3:
        raise ValueError(text)
    v = sum(abs(float(p)) / 60 ** i for i, p in enumerate(parts))
    return -v if parts[0].startswith("-") else v


def target_prefix(name, ra, dec):
    """File name prefix: the target's name, or its RA/Dec if left blank."""
    name = re.sub(r"[^\w+-]+", "_", name.strip()).strip("_")
    if name:
        return name
    h = round(ra / 15.0 * 60) % 1440
    d = round(abs(dec) * 60)
    return "RA%02dh%02dm_Dec%s%02dd%02dm" % (h // 60, h % 60, "-" if dec < 0 else "+", d // 60, d % 60)


def ask_target():
    while True:
        try:
            ra = parse_angle(input("Target RA J2000, hours (e.g. 5 35 17): "))
            dec = parse_angle(input("Target Dec J2000, degrees (e.g. -5 23 28): "))
            if 0 <= ra < 24 and -90 <= dec <= 90:
                name = input("Target name (blank = use RA/Dec): ")
                return ra * 15.0, dec, target_prefix(name, ra * 15.0, dec)
        except ValueError:
            pass
        print("Not understood, try again.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", required=True)
    ap.add_argument("--config")
    ap.add_argument("-p", "--port", default="/dev/ttyACM0")
    ap.add_argument("--skip-cal", action="store_true", help="reuse the saved calibration")
    ap.add_argument("--nudge-ms", type=int, default=4000)
    ap.add_argument("--slew-ms", type=int, default=4000)
    ap.add_argument("--tol", type=float, help="goto tolerance, arcmin (default 5%% of the field)")
    ap.add_argument("--drift", type=float, help="recentre beyond this, arcmin (default 5%% of the field)")
    ap.add_argument("--retries", type=int, default=10, help="moves without progress before giving up")
    ap.add_argument("--status-every", type=int, default=20, help="frames between battery/disk reports")
    ap.add_argument("--max-leg", type=float, default=10.0, help="degrees between solves")
    ap.add_argument("--battery-warn", type=float, default=30)
    ap.add_argument("--disk-warn", type=float, default=30)
    ap.add_argument("--disk-stop", type=float, default=10)
    a = ap.parse_args()

    from slewctl import Slew
    cfg = optics.Config(a.config)
    cfg.setup(a.setup)
    saved = cfg.get("calibration", {}).get(a.setup)
    if a.skip_cal and not saved:
        sys.exit("no saved calibration for %s: run without --skip-cal" % a.setup)
    mount = Slew(a.port)
    rig = Rig(cfg, a.setup, Camera(cfg.data), mount, a)
    try:
        rig.command("STOP")
        rig.check_disk()
        rig.check_battery()
        rig.check_settings()
        if a.skip_cal:
            cal = saved
            rig.read_limits()
            rig.set_map(cal["map"])
        else:
            input("Autocalibration moves all four directions. Set the drive speed, then press Enter. ")
            cal = rig.calibrate()
        sol = rig.last_sol or rig.where()
        rig.set_tolerances()
        rig.status()
        while True:
            ra, dec, prefix = ask_target()
            moves, err = rig.plan(cal, sol, ra, dec)
            print("Move %s.  Estimated time %.1f min." % (
                ", ".join("%.1f deg %s" % (x / 3600, d) for d, x in moves), rig.estimate(cal, moves) / 60))
            print("No horizon/pier limits: check the path is clear and watch the mount.")
            if input("Slew there? [y/N] ").lower() == "y":
                break
        n = int(input("Number of images: "))
        rig.prefix = prefix
        sol = rig.goto(cal, sol, ra, dec, a.tol * 60)
        notify("INFO", "on target")
        rig.image(cal, ra, dec, n)
        notify("INFO", "done: %d frames in %s" % (n, rig.cam.outdir))
    except Abort as e:
        notify("LOUD", str(e))
        return 1
    except KeyboardInterrupt:
        print("\nstopped by user")
        return 130
    finally:
        mount.send("STOP")
        mount.close()


if __name__ == "__main__":
    sys.exit(main())
