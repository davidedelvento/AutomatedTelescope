# Use

The automated plate-solve loop is not written yet (see [STATUS.md](STATUS.md)). This is what works today,
which obviously is not yet fully automated as the final goal of this project.

## Safety

There are no limit switches. Test with the motors unloaded, keep an eye on the
mount during first runs, and keep the firmware's `max_ms` limit low.

## Start of a session

1. Polar align.
2. Set the [G/S speed](#gs-speed) on the drive box.
3. Check the Pico link: `python3 slewctl.py status` from `pico/fw/` (add `-p /dev/ttyAMA0` for the UART).
4. Check the camera: `gphoto2 --auto-detect`.

## G/S speed

Set it by hand on the drive box: **4x** sidereal, or slower with a long focal length (e.g. when using a
barlow lens). The drive resets to 0.3x at every power-up, so this must be repeated at every use.

## Moving the mount

`slewctl.py nudge <direction> <ms>` moves at the G/S speed, `slew <direction> <ms>` moves fast (about 0.1°/s), and
`stop` releases everything. All commands are in the [reference](reference.md#protocol).

## Camera and plate solving

For calibration solves, shoot JPEG (Large, Fine) with gphoto2, which ASTAP handles. Keep NEF for the imaging runs;
`astap_cli` does not read NEF.

At time of writing,
the author’s optics are a 102 mm f/7 refractor (main), a 203 mm f/4.5 Newtonian and 28 to 250 mm lenses for a
piggyback camera, with a Nikon D5500. These will probably change, and the project should work just fine
with different gear.

Plain-Python (standard library only) tools that run on the Pi, or on any computer with `gphoto2` and `astap_cli`.
Copy `slewcal.example.json` to `slewcal.json` and edit it (sensor size, camera settings, one entry per optical setup);
`slewcal.json` is not tracked by git.

| File | Purpose |
|---|---|
| `solvetest.py` | Test tool: `info`, `camera-info`, `sysmon`, `solve`, `shoot`, `fovtest`, `speedtest` |
| `camera.py` | Headless `gphoto2` capture, with camera settings from the config |
| `solver.py` | `astap_cli` wrapper, including solving when the field of view is only roughly known |
| `optics.py` | Config file, image size (JPEG/PNG/FITS), image scale and field-of-view maths |
| `sysmon.py` | Pi temperature, throttling and under-voltage via `vcgencmd`, with warnings and a background logger |

Useful first commands: `python3 solvetest.py info`, `python3 solvetest.py camera-info`,
`python3 solvetest.py solve FILE --setup NAME`, `python3 solvetest.py fovtest FILE --setup NAME`.
