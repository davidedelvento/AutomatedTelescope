Which meter to use

* Use the manual meter, set to DC volts (the 2 V or 20 V range). The auto-selecting ZT-QB9 may switch to resistance mode at readings near 0 V, which is exactly what we're measuring.
* Probe between the transistor base and Pico GND.
* If the readings still wander, the cause is probably breadboard contact or an unterminated probe lead. Anything steady under about 0.1 V counts as "low".
* A phone camera also works as a second sensor for the optocoupler LED, since it's infrared and shows up as a purple glow.

Setup

* Install MicroPython for the Pico 2 (the RPI_PICO2 build from micropython.org) and pip install mpremote on the laptop.
* Leave the RJ-12 cable to the mount unplugged for all of these tests.
* Copy the script, but not as main.py, because the board must stay idle after a watchdog reset:
`mpremote cp bench_test.py :`

Tests

1. Sanity check per channel (confirms the 5.1 kΩ swap didn't break anything):
`mpremote exec "import bench_test as b; b.drive(1, 15)"`

* While the pin is high, the base should read about 0.6 to 0.8 V; pin 2 should read about 0.1 to 0.3 V. After the 15 s it should go to about 5 V.
Repeat with channels 2 to 4.

2. E9 check without a reset (no meter needed):
`mpremote exec "import bench_test as b; b.e9_input(1)"`

* It runs 10 high-then-release cycles and prints PASS only if the pin always reads 0 after release. Run it for each channel.

3. Watchdog and E9 check (the important one):
`mpremote exec "import bench_test as b; b.e9_wdt(1)"`

The pin goes high for 5 s, then the firmware freezes. The mpremote connection will drop about 2 s later, which is expected. Watch two things:

* After the reset, the base voltage should stay below about 0.3 V for at least a minute. Near 1 V or more means the pin latched.
* Pin 2 during the freeze, should be low for the 5 s hold, then jump to about 5 V about 2 s after the "FREEZING" message. That
is your release time. Start a phone stopwatch at the message and note when the meter flips. Meter refresh is slow, so roughly
2 to 2.5 s is a pass, while much longer than 3 s is not.
After the reset, pin 2 should stay near 5 V for at least a minute. If it ever drops below 4 V, tell me. 
The base reading (below about 0.3 V) is still worth taking as a cross-check, but pin 2 is the one that matters.

Do this 3 times per channel. I cut it from the 10 I mentioned earlier, because the automated test 2 covers repetition. We can add runs if any result looks odd. Take the meter reading before running the next command, then optionally run b.status() to confirm the board came back from a watchdog reset. status() reconfigures the pins, so measure first.

If readings on the base of the transistor are below 0.3 V after a reset, that's all good.
