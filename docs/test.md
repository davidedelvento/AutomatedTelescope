# Test

[Circuit](#bench-tests-for-the-circuit) · [Firmware](#firmware-first-run) · [Pi](#raspberry-pi-checks) · [Software](#software-tests)

## Bench tests for the circuit

Checks the four optocoupler channels with a multimeter before the mount is
connected. Keep the RJ-12 cable to the mount **unplugged** for all of them.
Diagrams: [single channel](images/1_first_test_optocoupler_breadboard.svg),
[four channels with the Pico](images/2_four_channel_pico_optocoupler_breadboard_labeled.svg).

`E9` in the test names refers to RP2350 erratum E9: a pin driven high and then
released can stay latched high. The external pull-down (R2) is what prevents
the transistor from being held on.

### Equipment

- A manual multimeter on DC volts (2 V or 20 V range). Auto-selecting meters may switch to resistance mode near 0 V, which is exactly the range being measured.
- Probe between the transistor base and Pico GND. If readings wander, suspect breadboard contact or an unterminated probe lead. Anything steady under about 0.1 V counts as "low".

### Setup

1. Install MicroPython for the Pico 2 (RPI_PICO2 build, micropython.org) and `pip install mpremote`.
2. From `pico/test_pico/`, copy the script, **not as `main.py`**, because the board must stay idle after a watchdog reset:
   `mpremote cp bench_test.py :`

### Tests (repeat for channels 1 to 4)

1. **Sanity check:** `mpremote exec "import bench_test as b; b.drive(1, 15)"`
   While the pin is high, the base reads about 0.6 to 0.8 V and optocoupler pin 2 about 0.1 to 0.3 V. After the 15 s, pin 2 goes to about 5 V.

2. **Latch check without a reset (no meter needed):** `mpremote exec "import bench_test as b; b.e9_input(1)"`
   Runs 10 high-then-release cycles and prints PASS only if the pin always reads 0 after release.

3. **Watchdog and latch check (the important one):** `mpremote exec "import bench_test as b; b.e9_wdt(1)"`
   The pin goes high for 5 s, then the firmware freezes and the watchdog resets the board about 2 s later; the mpremote connection drops, which is expected. Watch two things:
   - Pin 2 stays low during the 5 s hold, then jumps to about 5 V when the board resets. Time it with a stopwatch started at the "FREEZING" message: about 2 to 2.5 s passes, much longer than 3 s fails.
   - After the reset, pin 2 should stay near 5 V for at least a minute (below 4 V is a failure: the pin latched). The base should stay below about 0.3 V; near 1 V or more also means it latched.

   Run this 3 times per channel, taking the meter reading before the next command. Afterwards `b.status()` confirms the board came back from a watchdog reset, but it reconfigures the pins, so measure first.

## Firmware first run

Keep the RJ-12 cable disconnected. Run the commands with `python3 slewctl.py` from `pico/fw/`.

1. `status` -> `OK ... state=idle outputs=0000`.
2. `nudge 1 5000` with the multimeter on optocoupler pin 2 of channel 1: low (about 0.1-0.4 V) for 5 s, then back to about 4.2 V. Repeat for 2-4.
3. `slew N 3000 200`: channel 1 low, 200 ms later channel 2 low too, both release together after 3 s.
4. `stop` during a move releases immediately.
5. Start `nudge 1 30000 --no-wait`, then close the terminal: the channel must release about 2 s later.
6. Over the jumpers: `python3 slewctl.py -p /dev/ttyAMA0 status` should show `link=uart uart=ok`. Repeat steps 4 and 5
   over the UART. Then unplug the TX or RX jumper in the middle of a long `nudge`: the channel must release about
   2 s later.
7. Only then connect the mount, Dec axis first.

Then calibrate `map_*` and `gap_ms` on the real drive. The default `map_*` is a guess: on the author’s wiring, channels 1 and 2 are RA, although they default to N and S.

## Raspberry Pi checks

- Camera: `gphoto2 --auto-detect`, then `gphoto2 --capture-image-and-download --filename test.%C`
- Plate solver: `astap_cli -h`, then solve any existing star photo. On the Raspberry Pi 5, preliminary tests indicate plate solving in about 3 to 10 seconds
  if a close-enough FOV is provided, or 25+ seconds if it is not (the design takes this into account). If you use a different board, note the command that
  worked and how long it took, since if it's too slow you may need to design around it.
- Pico: plug it in and run `python3 slewctl.py status` from `pico/fw/`.

## Software tests

No hardware needed: run `tests/run_all.sh`. See [tests/](../tests/README.md).
