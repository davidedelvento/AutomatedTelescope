#!/bin/sh
# Runs every test in its own process (they stub different things). No hardware needed.
set -e
cd "$(dirname "$0")/.."
python3 tests/test_firmware.py
python3 tests/test_slewctl_e2e.py
python3 tests/test_pi_tools.py
