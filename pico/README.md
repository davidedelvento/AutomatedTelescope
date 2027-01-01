# Pico

The Pico is a safety net between the computer and the mount. If the computer freezes or goes silent during a move, the
Pico releases the buttons after about 2 s. If the Pico’s own firmware freezes, its hardware watchdog resets the board,
which also releases them.

- [fw/](fw/README.md): firmware and host test tool
- [test_pico/](test_pico/README.md): circuit bench tests
