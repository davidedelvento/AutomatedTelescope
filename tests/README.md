# Tests

No hardware needed. Plain Python, no test framework: `tests/run_all.sh`.

| File | What it checks |
|---|---|
| `test_firmware.py` | Pico firmware logic on a fake RP2350 with a virtual clock: nudge and slew sequencing, the A-to-B gap, single-write release, STOP, host loss, limits, config persistence, release fallback |
| `test_slewctl_e2e.py` | `slewctl.py` talking to the real firmware logic over a pseudo-terminal (needs `pyserial`) |
| `test_pi_tools.py` | `pi/` tools against fake `astap_cli`, `gphoto2` and `vcgencmd` in `fakebin/`: field-of-view strategy, learned focal length, `fovtest`, `speedtest`, Pi health decoding |

The fakes follow the documented behaviour of the real tools. They prove the logic, not the real hardware or ASTAP,
so passing here does not replace the bench tests and the on-sky checks.
