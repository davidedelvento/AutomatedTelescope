# Handoff: Pico slew controller for Losmandy GM8 / 492 drive

## 1. Goal and context

The user lives in Boulder, Colorado, and wants to run astrophotography from indoors in winter without a GoTo mount. The mount is a Losmandy GM8 with a 492 dual-axis motor drive. It is motorized on both axes but has no GoTo and no encoders or limit switches.

- **Optics:** 102 mm f/7 refractor (main), 203 mm f/4.5 Newtonian, manual-focus prime lenses 28 to 250 mm for a piggyback wide-field camera. Possibility to use barlow lenses on either telescope.
- **Cameras:** Nikon D5500 (best gphoto support, main choice), Nikon Z50 (support uncertain).
- **Polar alignment is redone each night and will be sloppy.** Plan: short exposures, many frames, stack in Siril, recenter every 30 to 60 minutes with plate solving.
- **Scope-side computer:** Raspberry Pi 5 4GB. Software: KStars/Ekos and INDI, local plate solving (ASTAP or StellarSolver). The Pico is the relay/optocoupler controller and talks to the computer over USB serial. For simplicity, it is a version without wireless (since a "local" computer is needed anyway to control the cameras, it can be wired to the Pico too)
- **The user will publish this on GitHub.** Make behavior configurable and calibratable because other 492 drives or mounts may behave differently. Users without a camera are not the target audience.
- The user is comfortable with electronics and soldering, has a 3D printer, a Raspberry Pi 5 4GB and a Pico 2 (RP2350), and has trouble with shipping, so prefer locally available parts.

## 2. Hardware (built on a breadboard)

Four identical channels. Tested only on a single channel without the Pico (with a switch).
Each channel:

- Pico GPIO, through R1 1 kΩ, to the base of a 2N2222A.
- R2 10 kΩ from base to emitter (pull-down). Emitter to Pico GND.
- Transistor collector to the optocoupler LED cathode (pin 2).
- +5 V (Pico VBUS) through R3 330 Ω to the LED anode (pin 1).
- Optocoupler output: collector (pin 4) to one direction pin of the 492 HC/CCD jack (RJ-12); emitters (pin 3) of all four tied together to the jack’s common pin.
- **Isolation:** the mount side shares no ground or supply with the Pico side. Keep a physical gap on the perfboard.
- Optocouplers are Lite-On LTV-816, rank C (CTR 200 to 400% at 5 mA, 25 °C), pin-compatible with the HCPL-817. Operating range -30 to +100 °C. The user read the datasheet plots: CTR is flat from -30 to 25 °C.
- GP2 to GP5 are in use for now on the breadboard, but might be changed if convenient for the on the "production" version, which will be  a pre-perforated PCB.
- Ask the user if you need to see a diagram.

### Why the transistor stage stays

Measured on the real drive, with a transistor driving the LED from 5 V:

| LED resistor | Approx. LED current | Line voltage when pressed |
| --- | --- | --- |
| 220 Ω | 17 mA | 50 to 60 mV |
| 1 kΩ | 3.8 mA | 110 to 120 mV |
| 1.1 kΩ | 3.5 mA | 130 mV |
| 1.33 kΩ | 2.9 mA | does not work (line stays at 1.6 V, motor dead) |

The jack’s lines idle at +1.6 V relative to common and sink about 3.5 mA when shorted. Failure is a hard cliff around 3 to 3.5 mA of LED current, so the line behaves like a current source. Direct drive from a Pico pin (about 4.5 to 6 mA) was rejected as too little margin. R3 = 330 Ω gives about 11 mA.

## 3. Measured behavior of the 492 (differs from the manual)

- **Single direction button:** moves at the speed set by the G/S button on the drive box. The drive resets to 0.3x sidereal at every power-up. The user can change it afterward only with the G/S button on the box.
- **Fast slew:** hold one direction (A), then press the opposite one (B): moves in direction A fast. B then A: moves in direction B. Engages instantly, regardless of the G/S setting. The manual’s 2-second wait for 32x was not observed; there is only one fast speed.
- **Fast speed:** about 10° in 100 s, so about 0.1°/s (about 24x sidereal). The manual says 16x. **Measure, do not assume.**
- **Releasing either button first:** the mount keeps its direction but drops to the G/S speed. So the firmware must release both pins at the same instant (one register write).
- **Axes:** the drive accepts one axis at a time. Pressing both axes stops both or accepts only the first (observations were not fully consistent). Treat the axes as mutually exclusive, and have the calibration routine test double-axis support in case other 492 versions allow it.
- The user’s calibration tests were done on the Dec axis, so tracking was not a factor. On RA, tracking adds or subtracts about 4% at fast speed, so east and west rates will differ; calibrate each direction separately.

## 4. Decisions already made

- The Pico is a real-time executor with safety logic. The host computer decides, using a closed loop: plate solve, compute the offset, send pulses, solve again.
- Moves are open-loop timed pulses; accuracy comes from the plate-solve loop. Speeds and timings are starting estimates only.
- **Recommended slow speed: 2x or 4x sidereal (about 30″/s or twice as much),** set by hand with G/S at the start of a session. A 3′ recenter takes about 6 s every 30 to 60 minutes. 0.3x wastes time; 8x and above has ramp and backlash error comparable to the correction. Drift from 0.5° of polar error is about 8″/min, well within the frame (about 114′ × 78′).
- Fast mode is for large moves only. At about 0.1°/s, a 90° slew takes about 15 minutes, so crossing the sky stays impractical.
- Calibration will be built into the software and writes a config file; constants are not hard-coded.

## 5. Firmware requirements, version 1

- **Platform:** Pico 2 (RP2350). Language is undecided. MicroPython is probably enough; use C/C++ SDK or PIO only if timing jitter becomes a problem. **Ask the user.**
- **Interface:** USB CDC serial, line-based text protocol with OK/ERR replies. Suggested commands:
  - `NUDGE <channel> <ms>`: single-button move at the G/S speed.
  - `SLEW <direction> <ms>`: fast move. Close the direction channel, wait the configured gap, close the opposite channel, hold, then release both together.
  - `STOP`: always accepted, releases everything.
  - `STATUS`, `SET <key> <value>`, `PING` (keep-alive).
- **Configuration (stored in flash):** channel-to-direction map, opposite-pair map, A-to-B gap, maximum command duration.
- **Safety:**
  - All outputs low at boot.
  - Only one axis active at a time. Never close opposite channels except inside the SLEW sequence 
  - Maximum single-command duration, configurable, default 60 to 120 s
  - Hardware watchdog: if keep-alives or commands stop for about 2 s, reset, so pins return to inputs and both buttons release.
  - Reject new motion commands while one is running, except STOP.
  - Release both opposing pins with a single GPIO mask write.

## 6. Later (not for v1)

- **Host-side calibration routine (Python, using the camera and plate solver):**
  - Fast and slow rates per direction (two durations, difference method).
  - **A-to-B gap scan:** try gaps 0, 1, 5, 20, 50, 100, 250, 500, 1000 ms, three times each, alternating directions. Success means fast displacement (about 0.15° in 1.5 s), consistent among all the tries, instead of slow (about 0.002°) or no movement . Pick a gap 2 to 3 times the smallest reliable value if still inside the working window; otherwise the middle of the window.
  - Test whether a given 492 accepts two axes at once.
  - Channel-to-direction mapping done for user's hardware, but might be different for others, make it part of calibration.
  - Write results to a config file the firmware or host reads.
- INDI driver or Ekos integration (guide-pulse driver or a dead-reckoning telescope driver); a plain Python plate-solve loop script is the simpler first step.
- Remote focuser using spare Pico pins (the user does not have the motor for remote focusing, so this is for even later).
- Perfboard, DIP sockets, screw terminals for the RJ-12 cable, 3D-printed enclosure with strain relief and a ventilated, insulated, lightly warmed design (outdoor use down to about -20 °C).
- GitHub README: how to find the jack pinout, how to run the optocoupler margin test, how to calibrate.

## 7. Open questions

- Firmware language and exact serial protocol.
- Whether the host will compute move sequences (recommended) or the Pico will accept target angles (not recommended for v1).

Start by confirming the open questions with the user, then write the firmware and a small host test script that can send each command. For simplicy, at first it may be better to use a laptop (running Ubuntu Linux) instead of the Pi to control the Pico
