# Pico slew controller (v0.1, untested on hardware)

Pico 2 (RP2350) + MicroPython. Presses the 492 drive's direction buttons through
four optocoupler channels. The host decides, the Pico executes timed presses and
makes sure nothing stays pressed.

## Install

1. Flash MicroPython for the Pico 2 (RPI_PICO2 build, micropython.org).
2. `pip install mpremote pyserial` on the laptop.
3. Copy the firmware (main.py last):
   ```
   mpremote cp firmware/slew.py :
   mpremote cp firmware/main.py :
   mpremote reset
   ```
4. Talk to it: `python3 host/slewctl.py status` (port `-p /dev/ttyACM0` by default).

**Updating later:** for 3 s after every boot the watchdog is not running and
Ctrl-C/mpremote works. Replug the Pico, then copy within 3 s. A Ctrl-C after
that releases the outputs and the watchdog resets the board 2 s later (by design).

## Defaults (all changeable with `SET`, stored in flash)

| key | default | meaning |
|---|---|---|
| `pin_1`..`pin_4` | 2, 3, 4, 5 | GPIO of channel 1-4 |
| `map_N/S/E/W` | 1, 2, 3, 4 | channel for each direction (**guess: calibrate**) |
| `pairs` | `NS,EW` | opposite pairs (= axes) |
| `gap_ms` | 50 | gap between the two presses in SLEW (**guess: calibrate**) |
| `max_ms` | 60000 | longest single command (1000..300000) |
| `host_timeout_ms` | 2000 | stop a move if no line arrives for this long; 0 = off |

## Protocol

Lines of text, `\n` terminated. Every command gets one `OK ...` or `ERR <CODE> <text>`.
Moves also send `DONE <reason> elapsed_us=<n>` when they end
(`COMPLETE`, `STOPPED`, `HOSTLOST`). Boot sends `READY ...`.

| command | effect |
|---|---|
| `PING` | `OK PONG`; keep-alive |
| `STATUS` | state, outputs (ch1..4), remaining time, uptime, whether the last reset was the watchdog |
| `NUDGE <N\|S\|E\|W\|1-4> <ms>` | one button, moves at the drive's G/S speed |
| `SLEW <dir\|ch> <ms> [gap_ms]` | fast move in `dir`: press `dir`, wait gap, press opposite, hold `ms`, release both with one register write |
| `STOP` | always accepted, releases everything |
| `GET [key]`, `SET <key> <value>`, `DEFAULTS` | config (SET/DEFAULTS refused while moving) |
| `REBOOT` | release and reset |

Error codes: `BADCMD BADARG RANGE BUSY NOCFG FLASH INTERNAL`.

While moving, **send a line (e.g. `PING`) at least every ~1 s**; `slewctl.py` does it for you.

## Safety behaviour

- All outputs low at boot; one motion at a time (`BUSY` otherwise).
- Opposite channels are closed together only inside `SLEW` (checked in code).
- Hard maximum duration per command.
- Host silent for `host_timeout_ms` while moving -> outputs released, `DONE HOSTLOST`.
- Hardware watchdog (2 s), fed once per loop pass. Firmware hang -> chip reset -> pins are inputs -> external pull-downs open the transistors.
- Release = one write to `GPIO_OUT_CLR` (address chosen by chip: RP2350 `0xD0000020`, RP2040 `0xD0000018`), verified by read-back; falls back to per-pin writes if the read-back fails (`release_fallbacks` in `STATUS`).

## First run checklist (RJ-12 cable disconnected)

1. `status` -> `OK ... state=idle outputs=0000`.
2. `nudge 1 5000` with the multimeter on optocoupler pin 2 of channel 1: low (about 0.1-0.4 V) for 5 s, then back to about 4.2 V. Repeat for 2-4.
3. `slew N 3000 200`: channel 1 low, 200 ms later channel 2 low too, both release together after 3 s.
4. `stop` during a move releases immediately.
5. Start `nudge 1 30000 --no-wait`, then close the terminal: the channel must release about 2 s later.
6. Only then connect the mount, Dec axis first.

Then calibrate `map_*` and `gap_ms` on the real drive.
