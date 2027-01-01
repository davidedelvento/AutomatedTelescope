# Status and decisions

Last updated 2026-12-31.
What is verified, what is not, what comes next, and why. For the goal, see the [overview](../../README.md).

## Next (suggested order)

1. Desk tests on the Pi that need no sky: `solvetest.py camera-info` (then fill in `camera.set_config`), a first
   `solvetest.py shoot`, and `speedtest` (ASTAP `-z` on a 24 MP frame). I think this is done according to [STATUS](../STATUS.md)
2. Bench-check the UART jumpers ([checklist](../test.md#3-firmware-first-run)), and measure the LED
   current when the Pico is powered through VSYS. Update `STATUS.md` with what you find. This cannot be done with the
   perfboard, replace with an end-to-end test instead
3. Decide the capture strategy for imaging runs: solving needs JPEG (`astap_cli` does not read NEF), stacking wants RAW.
   Either shoot RAW+JPEG and solve the JPEG, or take separate short solve exposures between imaging frames. What is there
   to decide here? RAW+JPEG seems best, what drawback does it have?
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

## Additional functionality not designed yet

- Default `map_*` gives N/S to channels 1 and 2, which are RA on the author’s wiring.
- Bracket: update it for the printed enclosure (it still uses a placeholder).
- Whether any 492 drive accepts two axes at once (calibration should test it).
- Nikon Z50 support with gphoto2.
- What `speedtest` shows for `-z` downsample on 24 MP frames (speed vs accuracy).
- Camera setting names/values for `set_config` (run `solvetest.py camera-info`).
- Real tolerances and solve times on the 102 mm refractor and the 203 mm Newtonian frames, with and without barlow.
- Exact observing coordinates and time-sync method for the sky-position prediction.
