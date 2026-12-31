# Pico slew controller (v0.2)

Pico 2 (RP2350) + MicroPython. Presses the 492 drive's direction buttons through
four optocoupler channels. The host decides, the Pico executes timed presses and
makes sure nothing stays pressed.

**New in v0.2:** a hardware UART link to the Pi (jumpers) served together with USB.
Everything else behaves as in v0.1. The UART link is covered by tests that use a fake
UART; it has **not** been tried on real jumpers yet.

## Install

1. Flash MicroPython for the Pico 2 (RPI_PICO2 build, micropython.org).
2. `pip install mpremote pyserial` on the laptop.
3. From this directory, copy the firmware (main.py last):
   ```
   mpremote cp slew.py :
   mpremote cp main.py :
   mpremote reset
   ```
4. Talk to it over USB: `python3 slewctl.py status` (port `-p /dev/ttyACM0` by default), or over the jumpers from the Pi:
   `python3 slewctl.py -p /dev/ttyAMA0 status` (check the device name on your Pi, see below).

**Updating later:** for 3 s after every boot the watchdog is not running and
Ctrl-C/mpremote works. Replug the Pico, then copy within 3 s. A Ctrl-C after
that releases the outputs and the watchdog resets the board 2 s later (by design).

## The two links

USB and the UART work at the same time; use whichever suits you. Programming is over USB only.

- A reply goes back on the link the command came from. `DONE` goes to the link that **started** the move.
  `STOP` is accepted from either link.
- While a move runs, the host-silence timer watches the link that started it. Keep-alives on the other link do not count.
- Anything that arrives on either link during the 3 s boot window is thrown away, so a command sent while booting
  is never executed late.
- Wiring, power and Pi-side setup: [docs/hardware](../../docs/hardware/README.md#connection-to-the-pi-usb-or-uart).
  The UART is 3.3 V only, 115200 baud, 8N1, on GP16 (TX, pin 21) and GP17 (RX, pin 22) by default.

## Defaults (all changeable with `SET`, stored in flash)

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

## Safety behaviour

- All outputs low at boot; one motion at a time (`BUSY` otherwise).
- Opposite channels are closed together only inside `SLEW` (checked in code).
- Hard maximum duration per command.
- Host silent for `host_timeout_ms` on the link that started the move -> outputs released, `DONE HOSTLOST`.
- Hardware watchdog (2 s), fed once per loop pass. Firmware hang -> chip reset -> pins are inputs -> external pull-downs open the transistors.
- Release = one write to `GPIO_OUT_CLR` (address chosen by chip: RP2350 `0xD0000020`, RP2040 `0xD0000018`), verified by read-back; falls back to per-pin writes if the read-back fails (`release_fallbacks` in `STATUS`).

## First run checklist (RJ-12 cable disconnected)

1. `status` -> `OK ... state=idle outputs=0000`.
2. `nudge 1 5000` with the multimeter on optocoupler pin 2 of channel 1: low (about 0.1-0.4 V) for 5 s, then back to about 4.2 V. Repeat for 2-4.
3. `slew N 3000 200`: channel 1 low, 200 ms later channel 2 low too, both release together after 3 s.
4. `stop` during a move releases immediately.
5. Start `nudge 1 30000 --no-wait`, then close the terminal: the channel must release about 2 s later.
6. Over the jumpers: `python3 slewctl.py -p /dev/ttyAMA0 status` should show `link=uart uart=ok`. Repeat steps 4 and 5
   over the UART. Then unplug the TX or RX jumper in the middle of a long `nudge`: the channel must release about
   2 s later.
7. Only then connect the mount, Dec axis first.

Then calibrate `map_*` and `gap_ms` on the real drive.
