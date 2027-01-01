# Tests

Run them in this order. Steps 1 and 2 use a breadboard, before you solder anything. Step 1 needs the mount; **after it,
keep the RJ-12 cable to the mount unplugged** until step 3 is done.

See [parts](hardware.md#parts) for more details on what you will need to purchase (or find in your electronics drawer).

[One channel](#1-one-channel-with-a-switch) · [Four channels](#2-four-channels-with-the-pico) · [Firmware](#3-firmware-first-run) · [Pi](#4-raspberry-pi) · [Software](#software-tests)

## 1. One channel with a switch

A switch (or a jumper) stands in for the computer and the optocoupler for one hand-controller button. This checks that the
optocoupler, transistor and resistors suit your mount. Power it from 5 V (a USB charger or 3 AA cells). Connect only one direction pin and the common pin of the
mount, with the motors unloaded.

![single channel](images/1_first_test_optocoupler_breadboard.svg)

To screen a batch of optocouplers, drive the LED with 5 V through 1 kΩ, feed the output with 5 V through about 1 kΩ,
and measure the output with the LED on. Rank C parts read 0.19 to 0.37 V; a part near the minimum CTR reads well above 1 V.

## 2. Four channels with the Pico

![four channels with the Pico](images/2_four_channel_pico_optocoupler_breadboard_labeled.svg)

Use a manual multimeter on DC volts; auto-ranging meters may switch to resistance mode near 0 V. Measure against Pico
GND. Below about 0.1 V counts as low. If readings wander, suspect a breadboard contact or a floating probe.

Install MicroPython and `mpremote` ([steps 1 and 2](software.md#pico-firmware)). Then, from `pico/test_pico/`, run
`mpremote cp bench_test.py :` (**not as `main.py`**: the board must stay idle after a watchdog reset).

Repeat for channels 1 to 4:

1. **Sanity check:** `mpremote exec "import bench_test as b; b.drive(1, 15)"`
   While the pin is high, the base reads about 0.6 to 0.8 V and optocoupler pin 2 about 0.1 to 0.3 V. After the 15 s, pin 2 goes to about 5 V.

2. **Latch check without a reset (no meter needed):** `mpremote exec "import bench_test as b; b.e9_input(1)"`
   Runs 10 high-then-release cycles and prints PASS only if the pin always reads 0 after release.

3. **Watchdog and latch check (the important one):** `mpremote exec "import bench_test as b; b.e9_wdt(1)"`
   The pin goes high for 5 s, then the firmware freezes and the watchdog resets the board about 2 s later; the mpremote connection drops, which is expected. Watch two things:
   - Pin 2 stays low during the 5 s hold, then jumps to about 5 V when the board resets. Time it with a stopwatch started at the "FREEZING" message: about 2 to 2.5 s passes, much longer than 3 s fails.
   - After the reset, pin 2 should stay near 5 V for at least a minute (below 4 V is a failure: the pin latched). The base should stay below about 0.3 V; near 1 V or more also means it latched.

   Run this 3 times per channel, taking the meter reading before the next command. Afterwards `b.status()` confirms the board came back from a watchdog reset, but it reconfigures the pins, so measure first.

## 3. Firmware first run

If you have not already installed the firmware ([step 3](software.md#pico-firmware)) for the previous test, do it now.
Then run these with `python3 slewctl.py` from `pico/fw/`.

1. `status` -> `OK ... state=idle outputs=0000` (sometimes the very first try fails but subsequent ones succeed).
2. `nudge 1 5000` with the multimeter on optocoupler pin 2 of channel 1: low (about 0.1-0.4 V) for 5 s, then back above 4 V. Repeat for 2-4.
3. `slew N 3000 200`: channel 1 low, 200 ms later channel 2 low too, both release together after 3 s.
4. `stop` during a move releases immediately.
5. Start `nudge 1 30000 --no-wait`, then close the terminal: the channel must release about 2 s later.
6. If you want to use the UART, which allows you to free one USB port from the Pi (which can be used later for e.g. a USB focuser)
   and makes for a cleaner internal cabling, you will need to test that too. Most computers don't have UART, so you must use
   a Raspberry Pi for this test: see last step of next section.
7. Only then connect the mount, Dec axis first.

Then calibrate `map_*` and `gap_ms` on the real drive. The default `map_*` is a guess: on the author’s wiring,
channels 1 and 2 are RA, but they default to N and S.

## 4. Raspberry Pi

First, [configure the Pi](software.md#raspberry-pi). Then, on the Pi command line interface, run the following

1. Camera: `gphoto2 --auto-detect`, then `gphoto2 --capture-image-and-download --filename test.%C`
2. Plate solver: `astap_cli -h`, then solve any star photo (which you may transfer to the Pi from somewhere).
  A Pi 5 takes about 3 to 10 s with a close field of view
  (FOV), and 25 s or more without one. On another computer, note the command and time: if it is too slow, you may need
  to design around it.
3. Connect to the Pico with a USB cable and see that you can use it from the Pi: `python3 slewctl.py status` from `pico/fw/`.
4. If you don't want to use the UART, you can ignore this step. Otherwise, disconnect the mount, shut off the Pi then
   **disconnect the USB cable linking the Pico to the Pi**. At that point, connect the Pi with the Pico, using power
   and UART jumpers as described in the [wiring section](hardware.md#wiring-the-pico-to-the-pi). Make sure to also
   set up the serial port on the Pi as described at the previous link. Next, re-run
   the [test from above](test.md#3-firmware-first-run) adding `-p /dev/ttyAMA0` to the `python` command, namely doing
   `python3 slewctl.py -p /dev/ttyAMA0 status` (then `nudge`, `slew` etc). The `status` should show `link=uart uart=ok`.
   To simulate a failure unplug the TX or RX jumper in the middle of a long `nudge`: the channel must release about 2 s later.

## Software tests

These need no hardware: run `tests/run_all.sh` ([details](../tests/README.md)).
