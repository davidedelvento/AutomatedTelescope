# Status and decisions

Last updated 2026-12-31.
What is verified, what is not, what comes next, and why.

## Goal and constraints

Image from indoors in winter with a motorized, non-GoTo mount (Losmandy GM8, 492 drive) with no encoders or limit
switches. Polar alignment is redone each night and is rough, so: short exposures, recentering every 30 to 60 minutes.
Settings are configurable and calibratable, because other drives may behave differently.

## Verified on real hardware

- Four-channel optocoupler board with the Pico: all channels behave. The idle-channel voltage dip seen on the breadboard
  (about 0.5 V sag before R3) was a breadboard/jumper problem.
- RP2350 erratum E9 and watchdog bench tests ([pico/test_pico](test.md#bench-tests-for-the-circuit)): pass with R2 = 5.1 kΩ.
  The watchdog releases a driven channel about 2 s after a firmware freeze.
- Perfboard built and enclosure printed. Current firmware moves the mount correctly over USB.
- Firmware v0.1 on the mount: moves, stop and watchdog behave as designed.
  Channels 1 and 2 are RA and channels 3 and 4 are Dec; the default `gap_ms` (50) works.
- `gphoto2` detects the Nikon D5500 and takes a picture. `astap_cli` (CLI-2024.05.01) solves on the Pi 5.

## Verified only on the desk (fake tools, or test images from other lenses)

- Pi tools in [pi/](use.md#camera-and-plate-solving): logic is covered by `tests/run_all.sh` with fake `astap_cli`, `gphoto2`, `vcgencmd`.
- ASTAP timings and tolerances come from 24 MP JPEGs at about 300 mm (3.0° × 4.5° field), not from the telescopes:
  `-fov` is the image height; hints from -30% to +40% off solve in about 6 s; auto scale about 25 s on that frame;
  a failed hint costs 7 to 36 s; a position hint barely helps (about 5 s vs 6 s). The real telescope frames have
  narrower fields and need their own `fovtest` and `speedtest`.
- `solvetest.py shoot` (capture, then solve) has not been run on the real camera yet; `camera-info` should be run first
  to learn the camera's setting names.

## Decisions

- Firmware in MicroPython. The Pico only executes timed presses; the host decides (plate-solve loop). Moves are open-loop;
  accuracy comes from solving again.
- One axis at a time. Fast slews (about 0.1°/s) are for large moves only.
- Watchdog 2 s, fed once per loop pass. While moving, a silent host (default 2 s) causes a software stop (`DONE HOSTLOST`)
  rather than a chip reset, so USB stays connected. The hardware watchdog covers firmware hangs.
- R2 = 5.1 kΩ (E9, see [the circuit](build.md#circuit)). Optocoupler stage and R3 = 330 Ω unchanged.
- Slow speed: [4x](use.md#gs-speed). 0.3x wastes time; at 8x and above, ramp and backlash errors rival the correction.
  Nominal focal length does not drive this choice; frames are large compared with the corrections.
- Pi to Pico link: USB or UART, both served by [the firmware](reference.md#the-two-links) (UART0 on GP16/GP17). The UART is
  tested with a fake only, **not on real jumpers yet**. Wiring, power and Pi setup: [build.md](build.md#connection-to-the-pi-usb-or-uart).
- Pi 5 runs headless (Raspberry Pi OS Lite). The capture/solve/correct loop runs autonomously on the Pi (in `tmux`), so
  a lost Wi-Fi link does not stop a session. Network: the Pi's own hotspot is preferred (same setup at home and on
  trips); joining the home Wi-Fi is acceptable. Ekos/INDI is not decided.
- Passive heatsink is enough for the Pi's duty cycle; the Pi 5 is specified from 0 °C, so the cold is the concern
  (enclosure design: insulated, lightly warmed).
- Solves use: measured focal length, then nominal, then ASTAP auto. The measured focal length is stored per optical
  setup in `slewcal.json` (not tracked) when it is new or changes by more than 2%.

## Next (suggested order)

1. Desk tests on the Pi that need no sky: `solvetest.py camera-info` (then fill in `camera.set_config`), a first
   `solvetest.py shoot`, and `speedtest` (ASTAP `-z` on a 24 MP frame).
2. Bench-check the UART jumpers ([checklist](test.md#firmware-first-run)), and measure the LED
   current when the Pico is powered through VSYS. Update `STATUS.md` with what you find.
3. Decide the capture strategy for imaging runs: solving needs JPEG (`astap_cli` does not read NEF), stacking wants RAW.
   Either shoot RAW+JPEG and solve the JPEG, or take separate short solve exposures between imaging frames.
4. Shared module: solve log, plausibility gates, failure counter, `notify()` (see "Designed, not built yet").
5. Calibration stages on a clear night, 102 mm refractor first with the drive at 4x. Directions are labelled provisionally:
   which of channels 1 and 2 is east, and which of 3 and 4 is north, comes out of the calibration.
6. Recentering loop; then the horizon profile, alarm path and optional hour-angle limit.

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

- Default `map_*` gives N/S to channels 1 and 2, which are RA on the author’s wiring.
- Bracket: update it for the printed enclosure (it still uses a placeholder).
- Whether any 492 drive accepts two axes at once (calibration should test it).
- Nikon Z50 support with gphoto2.

- What `speedtest` shows for `-z` downsample on 24 MP frames (speed vs accuracy).
- Camera setting names/values for `set_config` (run `solvetest.py camera-info`).
- Real tolerances and solve times on the 102 mm refractor and the 203 mm Newtonian frames, with and without barlow.
- Exact observing coordinates and time-sync method for the sky-position prediction.
