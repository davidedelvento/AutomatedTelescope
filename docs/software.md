# Software

[Pico firmware](#pico-firmware) · [Raspberry Pi](#raspberry-pi) · [UART link](#uart-link)

## Pico firmware

You need a Pico 2 (RP2350); an original Pico would probably work but is untested. The computer can be any laptop.

1. Flash MicroPython (the RPI_PICO2 build from micropython.org).
2. `pip install mpremote pyserial`
3. From `pico/fw/`, copy the firmware, `main.py` last:
   ```
   mpremote cp slew.py :
   mpremote cp main.py :
   mpremote reset
   ```
4. Check over USB: `python3 slewctl.py status` (the default port is `/dev/ttyACM0`).

**Updating later:** the watchdog starts 3 s after boot. Replug the Pico and copy within those 3 s. A Ctrl-C after that
releases the outputs, and the watchdog resets the board 2 s later (by design).

## Raspberry Pi

Tested target: Raspberry Pi 5 (the author uses one with 4 GB of RAM which seems a sweet spot between cost
and performance), headless, 64-bit Raspberry Pi OS Lite. Lite also avoids a desktop file manager grabbing the camera.

### SD card

Write it with the Raspberry Pi Imager (default options). For the author, the Imager did not set up SSH and wireless
correctly. If it does for you, great! Otherwise you can fix both problems as follows:


#### To enable SSH and create a user by hand:

```
touch /media/$USER/bootfs/ssh
echo "pi:$(echo 'raspberry' | openssl passwd -6 -stdin)" > /media/$USER/bootfs/userconf.txt
```

This sets the password to `raspberry`: change it after the first login.

#### Wireless:

1. Connect the Pi to an ethernet device. If it is a computer, set Ethernet to "Shared to other computers" in its Network Manager (IPv4 tab).
2. Find the Pi's IP address via the router or the computer, and ssh in.
3. Run `raspi-config` to set the locale and enable wireless.
4. Reboot and try it over wireless.

### Packages

```
sudo apt install vim tmux gphoto2 astap-cli python3-serial libimage-exiftool-perl
```

- If `astap-cli` is not packaged, get the arm64 build and a star database from [hnsky.org](https://www.hnsky.org) (ASTAP).
- Star database: D50 is expected to suit the ~1.9° × 1.3° field of a 102 mm f/7 refractor on an APS-C camera (not verified yet). D20 is smaller with fewer stars, D80 larger with more.
- Copy the database `.deb` to the Pi (`scp d50_star_database.deb pi@<ip>:~`), then:

```
sudo ln -s $(which astap_cli) /opt/astap/astap
sudo apt install ./d50_star_database.deb     # the "unsandboxed as root" notice can be ignored
```

### Serial access

To use the Pico without `sudo`: `sudo usermod -aG dialout $USER`, then log in again.

## UART link

Only needed with [jumpers instead of USB](hardware.md#wiring-the-pico-to-the-pi).

1. Run `sudo raspi-config`, Interface Options, Serial Port: disable the login console and enable the serial hardware.
2. Set up [serial access](#serial-access), then reboot.
3. From `pico/fw/`, `python3 slewctl.py -p /dev/ttyAMA0 status` should answer with `link=uart uart=ok`.

On a Pi 5, `/dev/ttyAMA0` is the header UART; `/dev/serial0` normally points to the separate debug connector. If there
is no answer, swap TX and RX, check the ground jumper, and check that nothing else is using the port.
