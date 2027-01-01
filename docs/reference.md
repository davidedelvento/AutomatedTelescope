# Reference

[492 drive](#the-492-drive) · [Links](#the-two-links) · [Protocol](#protocol) · [Settings](#settings) · [Safety](#safety-behaviour) · [Solving](#field-of-view-and-solve-times)

## The 492 drive

Each hand controller button is a plain switch between its own pin and a shared
common pin. The lines idle at +1.6 V (relative to common) and sink about 3.5 mA
when shorted. Measured behavior, which differs from the manual in places:

- **One direction pressed:** moves at the speed set by the G/S button on the drive box. It resets to 0.3x sidereal at every power-up.
- **Fast slew:** press one direction, then immediately the opposite one. The mount moves in the first direction, fast (about 0.1°/s). Pressing B then A moves in direction B. It engages instantly and ignores the G/S setting.
- **Releasing one of the two buttons first:** the mount keeps its direction but drops to the G/S speed. Release both at the same instant.
- **Axes:** only one axis moves at a time; pressing both axes stops both or accepts only the first.
- RA east and west rates differ slightly because tracking adds to or subtracts from the motion.

## The two links

USB and the UART work at the same time; use whichever suits you. Programming is over USB only.

- A reply goes back on the link the command came from. `DONE` goes to the link that **started** the move.
  `STOP` is accepted from either link.
- While a move runs, the host-silence timer watches the link that started it. Keep-alives on the other link do not count.
- Anything that arrives on either link during the 3 s boot window is thrown away, so a command sent while booting
  is never executed late.
- UART settings: 3.3 V, 115200 baud, 8N1, GP16 (TX) and GP17 (RX). [Wiring](hardware.md#wiring-the-pico-to-the-pi).

## Protocol

Lines of text, `\n` terminated. Every command gets one `OK ...` or `ERR <CODE> <text>`.
Moves also send `DONE <reason> elapsed_us=<n>` when they end
(`COMPLETE`, `STOPPED`, `HOSTLOST`). Boot sends `READY ...`.

| command | effect |
|---|---|
| `PING` | `OK PONG`; keep-alive |
| `STATUS` | state, outputs (ch1..4), remaining time, uptime, whether the last reset was the watchdog, which link asked (`link=`), UART state (`uart=off\|ok\|error`) |
| `NUDGE <N\|S\|E\|W\|1-4> <ms>` | one button, moves at the drive's G/S speed |
| `SLEW <dir\|ch> <ms> [gap_ms]` | fast move in `dir`: press `dir`, wait gap, press opposite, hold `ms`, release both with one register write |
| `STOP` | always accepted, releases everything |
| `GET [key]`, `SET <key> <value>`, `DEFAULTS` | config (SET/DEFAULTS refused while moving) |
| `REBOOT` | release and reset |

Error codes: `BADCMD BADARG RANGE BUSY NOCFG FLASH INTERNAL`.

While moving, **send a line (e.g. `PING`) at least every ~1 s**; `slewctl.py` does it for you.

## Settings

All can be changed with `SET` and are stored in flash.

| key | default | meaning |
|---|---|---|
| `pin_1`..`pin_4` | 2, 3, 4, 5 | GPIO of channel 1-4 |
| `map_N/S/E/W` | 1, 2, 3, 4 | channel for each direction (**guess: calibrate**) |
| `pairs` | `NS,EW` | opposite pairs (= axes) |
| `gap_ms` | 50 | gap between the two presses in SLEW (**guess: calibrate**) |
| `max_ms` | 60000 | longest single command (1000..300000) |
| `host_timeout_ms` | 2000 | stop a move if no line arrives on its link for this long; 0 = off |
| `uart_id` | 0 | hardware UART for the Pi link; -1 turns it off (applies after `REBOOT`) |
| `uart_tx`, `uart_rx` | 16, 17 | GPIOs of the UART; must differ from each other and from the channel pins (after `REBOOT`) |
| `uart_baud` | 115200 | (after `REBOOT`) |

## Safety behaviour

- All outputs low at boot; one motion at a time (`BUSY` otherwise).
- Opposite channels are closed together only inside `SLEW` (checked in code).
- Hard maximum duration per command.
- Host silent for `host_timeout_ms` on the link that started the move -> outputs released, `DONE HOSTLOST`.
- Hardware watchdog (2 s), fed once per loop pass. Firmware hang -> chip reset -> pins are inputs -> external pull-downs open the transistors.
- Release = one write to `GPIO_OUT_CLR` (address chosen by chip: RP2350 `0xD0000020`, RP2040 `0xD0000018`), verified by read-back; falls back to per-pin writes if the read-back fails (`release_fallbacks` in `STATUS`).

## Field of view and solve times

How the field of view is handled (measured on a 24 MP frame at about 300 mm, Raspberry Pi 5):

- ASTAP's `-fov` is the image **height**. Hints from about 30% too small to 40% too large still solved in about 6 s.
  ASTAP's own auto scale (`-fov 0`) took about 25 s, and a hint that is too far off fails after 7 to 36 s.
- Each optical setup has a nominal focal length. Solves try the measured focal length (once known), then the nominal one, then auto.
  The measured effective focal length is stored in `slewcal.json` when it is new or changes by more than 2%, so inaccurate
  engraved focal lengths and unknown barlow factors stop mattering after the first solve.
- A position hint (`-ra`, `-spd`, `-r 5`) made little difference (about 5 s against 6 s): the time is dominated by image
  loading and star detection. `solvetest.py speedtest` compares ASTAP's `-z` downsample settings for speed and accuracy.
- Portrait and landscape frames give the same result: the longer pixel side is matched to the sensor's long side.
