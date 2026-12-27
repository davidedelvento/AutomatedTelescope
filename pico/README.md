# Pico

In case the Raspberry Pi (or the other computer used as main controller) freezes,
crashes or has other problems, it might leave its output pins at a level
which is making the telescope slew, potentially at its faster rate. If the computer
is truly frozen, nothing will change there, and the slew will continue until the
telescope hits something or (if you have a really ideal setup where you can not ever
hit anything) it will make full turns and eventually pull the cables.

The Pico acts as a safety net in this circumstance: its
lower level implementation is less likely to freeze itself; but even if it does, its
own hardware watchdog kicks in, and stops the movement after few seconds of the problem.

| Directory | Contents |
|---|---|
| [test_pico/](test_pico/README.md) | Bench tests and breadboard diagrams for the optocoupler circuit |
| [pico_fw_v0.1/](pico_fw_v0.1/README.md) | MicroPython firmware that presses the drive's buttons, plus `slewctl.py`, a host-side test tool |


Requirements: a Pico 2 (RP2350) with MicroPython (RPI_PICO2 build from
micropython.org), and `pip install mpremote pyserial` on the computer. An older Pico (version 1)
would probably work fine too, but it is untested.

The circuit is
described in [docs/hardware.md](../docs/hardware.md). Run the bench tests first, with
the mount disconnected, then the firmware.
