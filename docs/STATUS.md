# Status and decisions

Last updated 2026-12-27.
The original design briefing is [handoff/0_slew_controller_gm8_492.md](handoff/0_slew_controller_gm8_492.md).
This file says what has happened since.

## Verified on real hardware

- Four-channel optocoupler board with the Pico: all channels behave. The idle-channel voltage dip seen on the breadboard
  (about 0.5 V sag before R3) was a breadboard/jumper problem.
- RP2350 erratum E9 and watchdog bench tests ([pico/test_pico](../pico/test_pico/README.md)): pass with R2 = 5.1 kΩ.
  The watchdog releases a driven channel about 2 s after a firmware freeze.
- Firmware v0.1 on the mount: moves, stop and watchdog behave as designed.
  Channels 1 and 2 are RA and channels 3 and 4 are Dec; the default `gap_ms` (50) works.
- `gphoto2` detects the Nikon D5500 and takes a picture. `astap_cli` (CLI-2024.05.01) solves on the Pi 5.

## Verified only on the desk (fake tools, or test images from other lenses)

- Pi tools in [pi/](../pi/README.md): logic is covered by `tests/run_all.sh` with fake `astap_cli`, `gphoto2`, `vcgencmd`.
- ASTAP timings and tolerances come from 24 MP JPEGs at about 300 mm (3.0° × 4.5° field), not from the telescopes:
  `-fov` is the image height; hints from -30% to +40% off solve in about 6 s; auto scale about 25 s on that frame;
  a failed hint costs 7 to 36 s; a position hint barely helps (about 5 s vs 6 s). The real telescope frames have
  narrower fields and need their own `fovtest` and `speedtest`.
- `solvetest.py shoot` (capture, then solve) has not been run on the real camera yet; `camera-info` should be run first
  to learn the camera's setting names.

## Decisions

- Firmware in MicroPython. The Pico only executes timed presses; the host decides (plate-solve loop).
- Watchdog 2 s, fed once per loop pass. While moving, a silent host (default 2 s) causes a software stop (`DONE HOSTLOST`)
  rather than a chip reset, so USB stays connected. The hardware watchdog covers firmware hangs.
- R2 = 5.1 kΩ (E9, see [hardware.md](hardware.md)). Optocoupler stage and R3 = 330 Ω unchanged.
- Slow-speed recommendation: 4x sidereal, set by hand with G/S each session (the drive resets to 0.3x at power-up).
  Nominal focal length does not drive this choice; frames are large compared with the corrections.
- Pi 5 runs headless (Raspberry Pi OS Lite). The capture/solve/correct loop runs autonomously on the Pi (in `tmux`), so
  a lost Wi-Fi link does not stop a session. Network: the Pi's own hotspot is preferred (same setup at home and on
  trips); joining the home Wi-Fi is acceptable. Ekos/INDI is not decided.
- Passive heatsink is enough for the Pi's duty cycle; the Pi 5 is specified from 0 °C, so the cold is the concern
  (enclosure design: insulated, lightly warmed).
- Solves use: measured focal length, then nominal, then ASTAP auto. The measured focal length is stored per optical
  setup in `slewcal.json` (not tracked) when it is new or changes by more than 2%.

## Designed, not built yet

- **Shared module** for the calibration and recentering code: JSON-lines solve log (UTC time, RA/Dec, scale, seconds,
  failure reason; slow solves and failures flagged and their images kept), plausibility gates before acting on a solution
  (scale within about 3% of the measured value, rotation and position jump limits), a time-based failure counter,
  and one `notify(level, message)` function instead of `print`. A failed solve never moves the mount.
- **Failure classification by prediction:** compute the alt/az of the frame centre from the last good solution; a failure
  while it is below a configured horizon/obstruction profile (azimuth/altitude table) means "target set or blocked"
  (alarm, stop imaging); a failure in clear sky means "sky blocked" (retry slowly, alarm after a configurable time).
  Pre-alarms before the limit is reached. Optional hour-angle limit for the pier/tripod.
- **Alarm path:** heartbeat from the Pi to a small listener on the indoor computer; missing heartbeats raise the alarm
  (dead-man's switch), plus push notifications if the network allows. Needs `site` coordinates in the config and a correct
  clock on the Pi (no internet on a hotspot: sync from the indoor computer or fit the RTC battery).
- **Calibration stages** (needs a clear night): channel-to-direction signs, slow and fast rates per direction (two
  durations, difference method), A-to-B gap scan, dual-axis test; results written to a config file and pushed to the Pico
  with `SET`.
- The drive keeps tracking whatever happens; the Pico cannot stop it. Ideas for later: periodically reverse RA, or
  switch the drive's power.

## Open questions

- What `speedtest` shows for `-z` downsample on 24 MP frames (speed vs accuracy).
- Camera setting names/values for `set_config` (run `solvetest.py camera-info`).
- Real tolerances and solve times on the 102 mm refractor and the 203 mm Newtonian frames, with and without barlow.
- Exact observing coordinates and time-sync method for the sky-position prediction.
