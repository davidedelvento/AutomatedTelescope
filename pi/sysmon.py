"""
sysmon.py - Raspberry Pi health (temperature, throttling, load) via vcgencmd.

Safe to import and call on any machine: if vcgencmd is not installed,
read() returns None. On a Pi, the user must be in the 'video' group for
vcgencmd to work without sudo (the default Pi OS user already is).
"""

import os
import re
import shutil
import subprocess
import threading
import time

# Bit meanings of `vcgencmd get_throttled`
THROTTLE_NOW = {
    0: "under-voltage NOW (check power supply and cable)",
    1: "ARM frequency capped NOW",
    2: "throttled NOW",
    3: "soft temperature limit active NOW",
}
THROTTLE_PAST = {
    16: "under-voltage has occurred since boot",
    17: "frequency capping has occurred since boot",
    18: "throttling has occurred since boot",
    19: "soft temperature limit has occurred since boot",
}

HOT_C = 75.0    # the soft limit starts at 80 C
COLD_C = 5.0    # board spec starts at 0 C; the SoC always reads above ambient


def _vcgencmd(*args):
    exe = shutil.which("vcgencmd")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def read():
    """Return {'temp_c', 'throttled', 'load1', 'time'} or None if not on a Pi."""
    t = _vcgencmd("measure_temp")
    th = _vcgencmd("get_throttled")
    if t is None and th is None:
        return None
    m = re.search(r"temp=(-?[\d.]+)", t or "")
    temp = float(m.group(1)) if m else None
    m = re.search(r"throttled=(0x[0-9a-fA-F]+)", th or "")
    flags = int(m.group(1), 16) if m else None
    load = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
    return {"temp_c": temp, "throttled": flags, "load1": load, "time": time.time()}


def warnings(r, hot_c=HOT_C, cold_c=COLD_C):
    """List of human-readable warnings for a reading (empty list = healthy)."""
    out = []
    if not r:
        return out
    t = r.get("temp_c")
    if t is not None:
        if t >= hot_c:
            out.append("SoC temperature high: %.1f C" % t)
        if t <= cold_c:
            out.append("SoC temperature low: %.1f C (enclosure cold; board spec starts at 0 C)" % t)
    f = r.get("throttled")
    if f:
        for table in (THROTTLE_NOW, THROTTLE_PAST):
            for bit, text in table.items():
                if f & (1 << bit):
                    out.append(text)
    return out


def summary(r):
    """One-line status, e.g. 'Pi 44.5 C, load 0.21, ok'."""
    if not r:
        return "Pi health: n/a (no vcgencmd)"
    w = warnings(r)
    return "Pi %s C, load %s, %s" % (
        "%.1f" % r["temp_c"] if r["temp_c"] is not None else "?",
        "%.2f" % r["load1"] if r["load1"] is not None else "?",
        "; ".join(w) if w else "ok")


class Monitor(threading.Thread):
    """Background logger. Appends 'iso_time,temp_c,throttled_hex,load1' to
    logfile every `interval` s and calls on_warning(text) once per new warning."""

    def __init__(self, logfile=None, interval=30.0, on_warning=print):
        threading.Thread.__init__(self, daemon=True)
        self.logfile = logfile
        self.interval = interval
        self.on_warning = on_warning
        self.latest = None
        self._halt = threading.Event()
        self._seen = set()

    def run(self):
        while not self._halt.is_set():
            r = read()
            self.latest = r
            if r:
                if self.logfile:
                    try:
                        with open(self.logfile, "a") as f:
                            f.write("%s,%s,%s,%s\n" % (
                                time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(r["time"])),
                                r["temp_c"],
                                hex(r["throttled"]) if r["throttled"] is not None else "",
                                r["load1"]))
                    except OSError:
                        pass
                current = set(warnings(r))
                for w in sorted(current - self._seen):
                    self.on_warning("SYSMON WARNING: " + w)
                self._seen = current
            self._halt.wait(self.interval)

    def stop(self):
        self._halt.set()
