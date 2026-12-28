"""
optics.py - configuration file handling and field-of-view / image-scale maths.

Config search order: explicit path, $SLEWCAL_CONFIG, ./slewcal.json,
~/.config/slewcal.json. See slewcal.example.json.

A "setup" is one optical configuration (scope, scope + barlow, a lens). Its
nominal focal length is a guess; after the first successful plate solve the
*measured* effective focal length is stored and used for all later solves, so
an inaccurate nominal value or an unknown barlow factor stops mattering.
"""

import json
import os
import struct
from pathlib import Path

ARCSEC_PER_RAD = 206264.806


class Config:
    def __init__(self, path=None):
        cands = [path, os.environ.get("SLEWCAL_CONFIG"), "slewcal.json",
                 os.path.expanduser("~/.config/slewcal.json")]
        self.path = None
        for c in cands:
            if c and os.path.exists(c):
                self.path = c
                break
        if self.path is None:
            raise FileNotFoundError("no slewcal.json found; copy slewcal.example.json to slewcal.json")
        with open(self.path) as f:
            self.data = json.load(f)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)

    def setup(self, name):
        try:
            return self.data["setups"][name]
        except KeyError:
            names = ", ".join(sorted(self.data.get("setups", {}))) or "(none)"
            raise KeyError("unknown setup %r; configured: %s" % (name, names))

    def sensor(self):
        s = self.data.get("sensor", {})
        return float(s.get("width_mm", 23.5)), float(s.get("height_mm", 15.6))


def image_size(path):
    """(width, height) in pixels for JPEG, PNG or FITS; None if unknown."""
    p = Path(path)
    with open(p, "rb") as f:
        head = f.read(16)
        f.seek(0)
        if head[:2] == b"\xff\xd8":
            return _jpeg_size(f)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            f.seek(16)
            return struct.unpack(">II", f.read(8))
        if head[:6] == b"SIMPLE":
            return _fits_size(f)
    return None


def _jpeg_size(f):
    f.seek(2)
    sof = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
    while True:
        b = f.read(1)
        if not b:
            return None
        if b != b"\xff":
            continue
        m = f.read(1)
        while m == b"\xff":
            m = f.read(1)
        if not m:
            return None
        marker = m[0]
        if marker in (0x00, 0x01) or 0xD0 <= marker <= 0xD9:
            continue
        seg = f.read(2)
        if len(seg) < 2:
            return None
        length = struct.unpack(">H", seg)[0]
        if marker in sof:
            data = f.read(5)
            if len(data) < 5:
                return None
            h, w = struct.unpack(">HH", data[1:5])
            return w, h
        f.seek(length - 2, 1)


def _fits_size(f):
    vals = {}
    for _ in range(40):                      # up to 40 header blocks
        block = f.read(2880)
        if not block:
            break
        for i in range(0, len(block), 80):
            card = block[i:i + 80].decode("ascii", "replace")
            if card.startswith("END"):
                return (vals["NAXIS1"], vals["NAXIS2"]) if "NAXIS1" in vals and "NAXIS2" in vals else None
            if card[:6].strip() in ("NAXIS1", "NAXIS2") and card[8] == "=":
                vals[card[:6].strip()] = int(card[10:30].split("/")[0])
    return None


def effective_focal(setup):
    """Measured focal length if known, otherwise the nominal one (mm)."""
    return float(setup.get("measured_focal_mm") or setup["focal_mm"])


def scale_arcsec_px(focal_mm, sensor_long_mm, img_w, img_h=None):
    """Image scale for a full-frame image at a focal length. Works for landscape
    and portrait: the longer pixel side always spans the sensor's long side."""
    n_long = max(img_w, img_h) if img_h else img_w
    pitch_mm = sensor_long_mm / n_long
    return ARCSEC_PER_RAD * pitch_mm / focal_mm


def focal_from_scale(scale, sensor_long_mm, img_w, img_h=None):
    n_long = max(img_w, img_h) if img_h else img_w
    return ARCSEC_PER_RAD * (sensor_long_mm / n_long) / scale


def fov_hint_deg(focal_mm, sensor_w_mm, img_w, img_h, basis="height"):  # sensor_w_mm = long side
    """The value to pass to ASTAP's -fov. `basis` is what ASTAP means by it:
    'height' (documented by ASTAP), 'width' or 'diagonal' (the -h text says 'diameter')."""
    s = scale_arcsec_px(focal_mm, sensor_w_mm, img_w, img_h) / 3600.0      # deg per pixel
    if basis == "width":
        return s * img_w
    if basis == "diagonal":
        return s * (img_w ** 2 + img_h ** 2) ** 0.5
    return s * img_h


def true_fov_deg(scale_arcsec, img_w, img_h):
    s = scale_arcsec / 3600.0
    return {"height": s * img_h, "width": s * img_w, "diagonal": s * (img_w ** 2 + img_h ** 2) ** 0.5}
