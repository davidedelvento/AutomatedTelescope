# Create pi SD card

With default options in the Raspberry Pi Imager (RPII)

# Fix SD card

For some reasons the RPII did not configuere things correctly for SSH. Fix them with:

```
touch /media/$USER/bootfs/ssh
echo "pi:$(echo 'raspberry' | openssl passwd -6 -stdin)" > /media/$USER/bootfs/userconf.txt
```

# Enable wireless

For some reason the RPII did not enable wireless correctly. Fix them by:

* connecting it to an ethernet device
  * if the device is a computer, say it so in the Network Manager Settings for Ethernet (IPv4 tab)
* identify its IP number via the router or via the computer
* ssh into it with username/password from above
* run `raspi-config` to set locale, enable wireless connections and what else is desired
* reboot and try to connect to it via wireless

# Install necessities

* sudo apt install vim tmux
* sudo apt install astap-cli gphoto2
* scp /nfs/Pictures/Astronomy/AutomatedLosmandy/d50_star_database.deb  pi@10.0.0.111:~ # or whatever IP address and username you set
  * this should be fine, but there is the D80 that is larger and more stars and the D20 which is smaller and fewer stars
* sudo ln -s $(which astap_cli) /opt/astap/astap
* sudo apt install ./d50_star_database.deb
   (it will spit out `Notice: Download is performed unsandboxed as root <etc>` which you can just ignore

# Confirm things work

* gphoto2 --auto-detect # should show your camera
* gphoto2 --capture-image-and-download --filename test.%C
* astap_cli -h
