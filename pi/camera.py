"""
camera.py - capture one frame with gphoto2 (headless, no GUI needed).

Camera settings (image format, ISO, shutter speed ...) go in the config under
camera.set_config and are applied on every capture, because they are cheap and
survive camera power cycles. Names and values are camera specific: run
`solvetest.py camera-info` to see what your camera calls them.
"""

import glob
import os
import subprocess
import time
from pathlib import Path


class CameraError(Exception):
    pass


PREFERRED = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".fits", ".fit")


class Camera:
    def __init__(self, cfg):
        c = cfg.get("camera", {})
        self.exe = c.get("gphoto2", "gphoto2")
        self.outdir = Path(os.path.expanduser(c.get("outdir", "~/captures")))
        self.set_config = c.get("set_config", {})
        self.exposure_s = float(c.get("exposure_s", 5))
        self.port = c.get("port")      # e.g. "usb:001,004", optional

    def _base_cmd(self):
        cmd = [self.exe]
        if self.port:
            cmd += ["--port", self.port]
        return cmd

    def _run(self, args, timeout):
        try:
            r = subprocess.run(self._base_cmd() + args, capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError:
            raise CameraError("gphoto2 not found (sudo apt install gphoto2)")
        except subprocess.TimeoutExpired:
            raise CameraError("gphoto2 timed out")
        return r

    def detect(self):
        return self._run(["--auto-detect"], 15).stdout

    def get_config(self, name):
        r = self._run(["--get-config", name], 15)
        return (r.stdout + r.stderr).strip()

    def capture(self, name=None, exposure_s=None):
        """Take one picture, return the Path of the image file."""
        self.outdir.mkdir(parents=True, exist_ok=True)
        name = name or time.strftime("cap_%Y%m%d_%H%M%S")
        base = str(self.outdir / name)
        args = []
        for k, v in self.set_config.items():
            args += ["--set-config", "%s=%s" % (k, v)]
        args += ["--capture-image-and-download", "--filename", base + ".%C", "--force-overwrite"]
        exp = self.exposure_s if exposure_s is None else exposure_s
        r = self._run(args, exp + 45)
        files = [Path(p) for p in glob.glob(glob.escape(base) + ".*")]
        if r.returncode != 0 or not files:
            raise CameraError("capture failed (exit %s): %s" % (r.returncode, (r.stdout + r.stderr).strip()[-400:]))
        files.sort(key=lambda p: (p.suffix.lower() not in PREFERRED, p.name))
        return files[0]
