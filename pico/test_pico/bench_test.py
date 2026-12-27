"""
bench_test.py - Pico 2 bench tests for the slew controller hardware.

Run from a computer with mpremote, e.g.:
    mpremote cp bench_test.py :
    mpremote exec "import bench_test as b; b.drive(1, 15)"

Do NOT install this as main.py. After a watchdog reset the Pico must be
left completely idle so you can measure the real post-reset pin state.

Keep the RJ-12 cable to the mount DISCONNECTED for all of these tests.
"""

import machine
import time
from machine import Pin

# Channel number -> Pico GPIO number (edit if your wiring differs)
CHANNEL_PINS = {1: 2, 2: 3, 3: 4, 4: 5}

WDT_TIMEOUT_MS = 2000


def _release_all():
    """Every channel pin to plain input, no pull (the post-reset state)."""
    for gp in CHANNEL_PINS.values():
        Pin(gp, Pin.IN)


def _check(ch):
    if ch not in CHANNEL_PINS:
        raise ValueError("channel must be one of %s" % sorted(CHANNEL_PINS))


def drive(ch, seconds=15):
    """
    Sanity check: drive one channel high for a while, then release.
    Measure with the meter (DC volts) between the transistor BASE and
    Pico GND:   expected about 0.6 to 0.8 V while driven.
    Optocoupler LED should light (it is infrared: look at it through
    a phone camera).
    """
    _check(ch)
    _release_all()
    gp = CHANNEL_PINS[ch]
    print("Channel %d (GP%d) HIGH for %d s ..." % (ch, gp, seconds))
    Pin(gp, Pin.OUT, value=1)
    time.sleep(seconds)
    Pin(gp, Pin.OUT, value=0)
    Pin(gp, Pin.IN)
    print("Released.")


def e9_input(ch, cycles=10, hold_ms=2000):
    """
    Automated E9 check, no multimeter needed, no reset involved.
    Drive the pin high, then turn it into a plain input and read it back
    at several delays. With the external pull-down working, every read
    after release should be 0. A 1 means the pin is stuck high (latched).
    """
    _check(ch)
    _release_all()
    gp = CHANNEL_PINS[ch]
    delays_ms = (5, 50, 500, 2000)
    bad = 0
    print("Channel %d (GP%d): %d cycles" % (ch, gp, cycles))
    for i in range(cycles):
        Pin(gp, Pin.OUT, value=1)
        time.sleep_ms(hold_ms)
        p = Pin(gp, Pin.IN)  # input, no pull
        reads = []
        t0 = time.ticks_ms()
        for d in delays_ms:
            wait = d - time.ticks_diff(time.ticks_ms(), t0)
            if wait > 0:
                time.sleep_ms(wait)
            reads.append(p.value())
        flag = ""
        if any(reads):
            bad += 1
            flag = "   <-- STUCK HIGH"
        print("  cycle %2d: reads at %s ms = %s%s" % (i + 1, delays_ms, reads, flag))
    print("Result: %d of %d cycles latched high." % (bad, cycles))
    print("PASS" if bad == 0 else "FAIL")


def e9_wdt(ch, hold_s=5):
    """
    Watchdog test for one channel. The mpremote connection WILL drop; that
    is expected.

      1. Drives the channel HIGH for hold_s seconds, feeding the watchdog.
      2. Stops feeding it and freezes in an infinite loop.
      3. About 2 s later the watchdog resets the chip. Nothing runs
         afterwards, so the pin stays in its true reset state.

    What to observe:
      - The optocoupler LED (phone camera) turns off about 2 s after the
        freeze. That is the release time.
      - Meter, DC volts, BASE to Pico GND, after the reset: expected
        below about 0.3 V and staying there for at least a minute.
        Near 1 V or more means the pin latched and the transistor
        could stay on.

    Do the meter reading BEFORE running status(), which reconfigures pins.
    """
    _check(ch)
    _release_all()
    gp = CHANNEL_PINS[ch]
    wdt = machine.WDT(timeout=WDT_TIMEOUT_MS)
    Pin(gp, Pin.OUT, value=1)
    print("Channel %d (GP%d) HIGH, feeding watchdog for %d s" % (ch, gp, hold_s))
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < hold_s * 1000:
        wdt.feed()
        time.sleep_ms(100)
    print("FREEZING now. Watchdog should reset in about 2 s.")
    print("Measure base voltage after the reset.")
    while True:
        pass


_CAUSES = {
    getattr(machine, "PWRON_RESET", -1): "power-on / USB plug-in",
    getattr(machine, "HARD_RESET", -2): "hard reset",
    getattr(machine, "WDT_RESET", -3): "WATCHDOG reset",
    getattr(machine, "SOFT_RESET", -4): "soft reset",
}


def status():
    """
    Print the last reset cause, so you can confirm that the board really
    came back from a watchdog reset. This reads the pins (turns them into
    inputs), so take your multimeter readings first.
    """
    c = machine.reset_cause()
    print("Last reset cause: %s (code %s)" % (_CAUSES.get(c, "other"), c))
    for ch, gp in sorted(CHANNEL_PINS.items()):
        print("  channel %d (GP%d) reads %d" % (ch, gp, Pin(gp, Pin.IN).value()))
