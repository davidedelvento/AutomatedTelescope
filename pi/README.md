# Raspberry Pi setup

Target: Raspberry Pi 5 (4 GB), headless, 64-bit Raspberry Pi OS Lite. Lite also
avoids a desktop file manager grabbing the camera.

## 1. SD card

Create it with the Raspberry Pi Imager (default options). The Imager did not
configure SSH and wireless correctly for the author, so they were manually fixed later with:

```
touch /media/$USER/bootfs/ssh
echo "pi:$(echo 'raspberry' | openssl passwd -6 -stdin)" > /media/$USER/bootfs/userconf.txt
```

This sets `raspberry` as password, change it after the first login.

Wireless:

1. Connect the Pi to an ethernet device. If it is a computer, set Ethernet to "Shared to other computers" in its Network Manager (IPv4 tab).
2. Find the Pi's IP address via the router or the computer, and ssh in.
3. Run `raspi-config` to set the locale and enable wireless.
4. Reboot and try it over wireless.

## 2. Packages

```
sudo apt install vim tmux gphoto2 astap-cli python3-serial
```

- If `astap-cli` is not packaged, get the arm64 build and a star database from [hnsky.org](https://www.hnsky.org) (ASTAP).
- Star database: D50 is expected to suit the ~1.9° × 1.3° field of a 102 mm f/7 refractor on an APS-C camera (not verified yet). D20 is smaller with fewer stars, D80 larger with more.
- Copy the database `.deb` to the Pi (`scp d50_star_database.deb pi@<ip>:~`), then:

```
sudo ln -s $(which astap_cli) /opt/astap/astap
sudo apt install ./d50_star_database.deb     # the "unsandboxed as root" notice can be ignored
```

- Serial access to the Pico without sudo: `sudo usermod -aG dialout $USER`, then log in again.

## 3. Check that everything works

- Camera: `gphoto2 --auto-detect`, then `gphoto2 --capture-image-and-download --filename test.%C`
- Plate solver: `astap_cli -h`, then solve any existing star photo. On the Raspberry Pi 5, preliminary tests indicate plate solving in about 3 to 10 seconds
  if a close-enough FOV is provided, or 25+ seconds if it is not (the design takes this into accout). If you use a different board, note the command that
  worked and how long it took, since if it's too slow you may need to design around it.
- Pico: plug it in and run `python3 slewctl.py status` from `pico/pico_fw_v0.1/`.

For calibration solves, shoot JPEG (Large, Fine) with gphoto2, which ASTAP
handles. Keep NEF for the real imaging runs; `astap_cli` does not read NEF.

## Tools in this directory

Plain-Python (standard library only) tools that run on the Pi, or on any computer with `gphoto2` and `astap_cli`.
Copy `slewcal.example.json` to `slewcal.json` and edit it (sensor size, camera settings, one entry per optical setup);
`slewcal.json` is not tracked by git.

| File | Purpose |
|---|---|
| `solvetest.py` | Test tool: `info`, `camera-info`, `sysmon`, `solve`, `shoot`, `fovtest`, `speedtest` |
| `camera.py` | Headless `gphoto2` capture, with camera settings from the config |
| `solver.py` | `astap_cli` wrapper, including solving when the field of view is only roughly known |
| `optics.py` | Config file, image size (JPEG/PNG/FITS), image scale and field-of-view maths |
| `sysmon.py` | Pi temperature, throttling and under-voltage via `vcgencmd`, with warnings and a background logger |

How the field of view is handled (measured on a 24 MP frame at about 300 mm, Raspberry Pi 5):

- ASTAP's `-fov` is the image **height**. Hints from about 30% too small to 40% too large still solved in about 6 s.
  ASTAP's own auto scale (`-fov 0`) took about 25 s, and a hint that is too far off fails after 7 to 36 s.
- Each optical setup has a nominal focal length. Solves try the measured focal length (once known), then the nominal one, then auto.
  The measured effective focal length is stored in `slewcal.json` when it is new or changes by more than 2%, so inaccurate
  engraved focal lengths and unknown barlow factors stop mattering after the first solve.
- A position hint (`-ra`, `-spd`, `-r 5`) made little difference (about 5 s against 6 s): the time is dominated by image
  loading and star detection. `solvetest.py speedtest` compares ASTAP's `-z` downsample settings for speed and accuracy.
- Portrait and landscape frames give the same result: the longer pixel side is matched to the sensor's long side.

Useful first commands: `python3 solvetest.py info`, `python3 solvetest.py camera-info`,
`python3 solvetest.py solve FILE --setup NAME`, `python3 solvetest.py fovtest FILE --setup NAME`.

## Mount setting

Set the drive's G/S speed by hand at the start of a session: 4x for everything
except the longest focal lengths (with a barlow), where a slower setting is
better. The drive resets to 0.3x at every power-up.

## Not decided yet

INDI/Ekos on the Pi (`indiserver`) has not been tried.
