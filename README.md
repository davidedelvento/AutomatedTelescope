
# Getting started

Setup to do before a clear night

Installations:

- OS: install 64-bit Raspberry Pi OS (Lite is fine for headless use).
- Packages: pyserial, gphoto2, and the arm64 ASTAP with its star database.
  - sudo apt install astap-cli if available. Otherwise get the arm64 or amd64 build from hnsky.org, plus a star database. For your ~1.9° × 1.3° field with the 102 mm, I believe D50 is the right size, but check ASTAP's database table.
- Serial access: add yourself to the dialout group so /dev/ttyACM0 works without sudo.
- Pico: plug it into the Pi and run slewctl.py status.
- Plate solve: solve a stored test image and time it, since solve time on the Pi 5 is the number I'd most like to know.
- Camera: run gphoto2 --capture-image-and-download [--filename test.%C] with the D5500. If you use a desktop OS image, a file manager may grab the camera first, which Lite avoids.
  - May need gphoto2 --auto-detect before
- Test a solve on any existing star photo (an old astrophoto works fine), then run astap_cli -h and send me the output plus the command that worked. I want to write the solve step from the real flags, not from memory.
- indiserver (?)

Configuration:

* set G/S speed at 4x for everything but the longest focal lengths with barlow

Notes:

* For the calibration solves, I’d shoot JPEG (Large, Fine) through gphoto2, which ASTAP handles, and keep NEF for the real imaging runs, since astap_cli does not handle NEF (no need to)
