# Handoff: putting it together

Last updated 2027-01-01. Where to resume work. What is verified and the decisions taken are in
[STATUS](../STATUS.md); build, test and use instructions are in [docs/](../README.md).

## How to work

- **Save the usage allowance.** Read this file, then only what the task needs. Say so before anything large.
- Discuss and ask before building; do not assume. What the user says about the hardware overrides the docs.
- Handoffs are only for resuming work: no other document should link to them.
- [0_slew_controller_gm8_492.md](0_slew_controller_gm8_492.md) is background and partly outdated (for example R2 is now
  5.1 kΩ). Do not read it unless needed.

## Where things stand

Perfboard built, enclosure printed, mount moves correctly over USB. UART not tried on hardware. The capture-then-solve
step has not run on the real camera. The bracket still has a placeholder.

## TODO

1. UART end-to-end test on the assembled unit, on the mount ([wiring](../hardware.md#wiring-the-pico-to-the-pi),
   [Pi setup](../software.md#uart-link)). The bench checklist cannot be done with the perfboard. Use short moves, and also
   pull a data jumper during a move: it must stop about 2 s later. Then update STATUS. For later
3. Monitor the Pi's temperature in the closed case, both hot and cold (`pi/sysmon.py`), and then adjust the enclosure
   (vents in the lid, or close openings from the bracket). Done: when running `solvetest.py fovtest` at room temperature,
   which took 2 minutes, the temperature climbed to 72 C and remained there. In the cold will be fine.
4. Desk tests on the Pi: `solvetest.py camera-info` (then fill in `camera.set_config`), a first `solvetest.py shoot`, and
   `speedtest`. STATUS does **not** show these as done: only `gphoto2` taking a picture and ASTAP solving. Done.
5. Capture strategy for imaging runs. Proposal: RAW+JPEG, solving the JPEG and stacking the RAW. The drawback is larger
   and slower downloads and more storage per frame. JPEG will be deleted immediately after solve, unless there is a problem.
6. Shared module: solve log, plausibility gates, failure counter, `notify()` (see "Designed, not built yet").
7. Calibration stages on a clear night, 102 mm refractor first with the drive at 4x. Directions are labelled provisionally:
   which of channels 1 and 2 is east, and which of 3 and 4 is north, comes out of the calibration.
8. Recentering loop; then the horizon profile, alarm path and optional hour-angle limit.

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

## Additional functionality not designed yet

- Default `map_*` gives N/S to channels 1 and 2, which are RA on the author’s wiring.
- Bracket: update it for the printed enclosure (it still uses a placeholder).
- Whether any 492 drive accepts two axes at once (calibration should test it).
- Nikon Z50 support with gphoto2.
- What `speedtest` shows for `-z` downsample on 24 MP frames (speed vs accuracy).
- Camera setting names/values for `set_config` (run `solvetest.py camera-info`).
- Real tolerances and solve times on the 102 mm refractor and the 203 mm Newtonian frames, with and without barlow.
- Exact observing coordinates and time-sync method for the sky-position prediction.
