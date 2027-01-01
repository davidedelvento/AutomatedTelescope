# Status and decisions

Last updated 2026-12-31. For the goal, see the [overview](../README.md).

## DONE and verified on real hardware

- Four-channel optocoupler board with the Pico: all channels behave. The idle-channel voltage dip seen on the breadboard
  (about 0.5 V sag before R3) was a breadboard/jumper problem.
- RP2350 erratum E9 and watchdog bench tests ([pico/test_pico](test.md#2-four-channels-with-the-pico)): pass with R2 = 5.1 kΩ.
  The watchdog releases a driven channel about 2 s after a firmware freeze.
- Perfboard built and enclosure printed. Current firmware moves the mount correctly over USB.
- Firmware v0.1 on the mount: moves, stop and watchdog behave as designed.
  Channels 1 and 2 are RA and channels 3 and 4 are Dec; the default `gap_ms` (50) works.
- `gphoto2` detects the Nikon D5500 and takes a picture. `astap_cli` (CLI-2024.05.01) solves on the Pi 5.

## DONE but verified only on the desk (fake tools, or test images from other lenses)

- Pi tools in [pi/](use.md#camera-and-plate-solving): logic is covered by `tests/run_all.sh` with fake `astap_cli`, `gphoto2`, `vcgencmd`.
- [ASTAP timings and tolerances](reference.md#field-of-view-and-solve-times) come from a 24 MP frame at about 300 mm
  (3.0° × 4.5°), not from the telescopes. The narrower telescope fields need their own `fovtest` and `speedtest`.
- `solvetest.py shoot` (capture, then solve) has not been run on the real camera yet; `camera-info` should be run first
  to learn the camera's setting names.

## Decisions

- Firmware in MicroPython. The Pico only executes timed presses; the host decides (plate-solve loop). Moves are open-loop;
  accuracy comes from solving again.
- One axis at a time. Fast slews (about 0.1°/s) are for large moves only.
- Watchdog 2 s, fed once per loop pass. While moving, a silent host (default 2 s) causes a software stop (`DONE HOSTLOST`)
  rather than a chip reset, so USB stays connected. The hardware watchdog covers firmware hangs.
- R2 = 5.1 kΩ (E9, see [the circuit](hardware.md#r2-must-be-82-kω-or-lower)). Optocoupler stage and R3 = 330 Ω unchanged.
- Slow speed: [4x](use.md#gs-speed). 0.3x wastes time; at 8x and above, ramp and backlash errors rival the correction.
  Nominal focal length does not drive this choice; frames are large compared with the corrections.
- Pi to Pico link: USB or UART, both served by [the firmware](reference.md#the-two-links) (UART0 on GP16/GP17). The UART is
  tested with a fake only, **not on real jumpers yet**. See [wiring](hardware.md#wiring-the-pico-to-the-pi) and [Pi setup](software.md#uart-link).
- Pi 5 runs headless (Raspberry Pi OS Lite). The capture/solve/correct loop runs autonomously on the Pi (in `tmux`), so
  a lost Wi-Fi link does not stop a session. Network: the Pi's own hotspot is preferred (same setup at home and on
  trips); joining the home Wi-Fi is acceptable. Ekos/INDI is not decided.
- Passive heatsink should be enough for the Pi's expected duty cycle; the Pi 5 is specified from 0 °C, so the cold could
  be a concern. The current enclosure design is not fully vented, using the Pi waste heat to keep temperature within specs.
- Settings are configurable and calibratable, because other drives may behave differently.

## Work in Progress

- Finish a few intermediate steps
- Putting it all together
