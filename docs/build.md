# Build

[Circuit](#circuit) · [Perfboard](#perfboard) · [The 492 drive](#the-492-drive) · [Other mounts](#adapting-to-another-mount) · [Pico](#pico-firmware) · [Pi](#raspberry-pi) · [Pico to Pi](#connection-to-the-pi-usb-or-uart) · [Enclosure](#enclosure) · [Bracket](#bracket)

Build in this order, and run the matching [tests](test.md) before connecting the mount.

## Circuit

The whole point of this project is to have a computer control a motorized mount with a hand controller
or an autoguider port. The first step is to make sure that your mount can be driven with something
external. To maintain electrical separation one could use relays or optocouplers. The author chose
the latter, but the project can be easily modified to use the former. To accomplish that first step
the author used this circuit.

![single channel](images/1_first_test_optocoupler_breadboard.svg)

Obviously, per se this circuit does not have any functionality, since it simply replaces one button
from the hand controller with a switch in the breadboard. Electrically, though, the test is important,
to verify that optocoupler, transistor and resistors are adequately chosen for your hardware. The
values in the diagram worked fine in the author's Losmandy 492 mount drive.

As a second step, one needs to make sure a computer GPIO output (not a switch) can drive the whole thing, and
to reduce the number of steps, let's also try all channels together.
The author chose a Raspberry Pi Pico 2 to drive four optocouplers whose outputs act as extra buttons in
parallel with the hand controller, on the 492's HC/CCD jack (RJ-12).

This also worked fine:
![four channels with the Pico](images/2_four_channel_pico_optocoupler_breadboard_labeled.svg).

### Parts

- 1 Raspberry Pi Pico 2 (RP2350)
- 4 × 2N2222A
- 4 × optocoupler, Lite-On LTV-816 rank C (CTR 200 to 400%); the HCPL-817 / PC817 family is pin-compatible
- 4 × R1 1 kΩ, 4 × R2 5.1 kΩ, 4 × R3 330 Ω  (a more common 4.7 instead of 5.1 kΩ would work just fine)
- 1 × RJ-12 cable 
- 1 or 2 × RJ-12 sockets (the second is needed to keep the hand controller connected)
- alternatively to the second RJ-12 socket, one can use an RJ-12 splitter

Most of these are available at [Sparkfun](https://www.sparkfun.com/)

### One channel

- Pico GPIO, through R1 (1 kΩ), to the transistor base. R2 (5.1 kΩ) from base to emitter. Emitter to Pico GND.
- Transistor collector to the optocoupler LED cathode (pin 2).
- Pico VBUS or VSYS (5 V) through R3 (330 Ω) to the LED anode (pin 1). The LED gets about 11 mA. VBUS is preferable because
  it provides slightly more voltage, however it can be used only if the Pico is powered via the USB connector.
- Optocoupler collector (pin 4) to the channel's direction pin on the jack. The emitters (pin 3) of all four go to the jack's common pin.
- The mount side shares no ground or supply with the Pico side; keep a physical gap on a perfboard.
- **R2 must be 8.2 kΩ or lower.** The RP2350 has an input-mode leakage erratum (E9): a pin that was driven high and
  then released can be held near 2 V instead of falling to 0 V when the pull-down is too weak. Raspberry Pi's
  workaround is an external pull-down of 8.2 kΩ or less. With a weaker R2, the transistor (and therefore the
  mount's button) could stay on after a watchdog reset, which is exactly the case the Pico is there to prevent.
  The first version used 10 kΩ; 5.1 kΩ passed the [bench tests](test.md#bench-tests-for-the-circuit) on the author's board
  (whether a given board is affected depends on the chip stepping, which was not checked).
- Default GPIOs are GP2 to GP5. Which channel goes to which jack pin is found by trial and set in the firmware config.

### Why the transistor stage

The jack lines behave like a current source (about 3.5 mA when shorted, +1.6 V
idle). Measured on the real drive, with a transistor driving the LED from 5 V:

| LED resistor | LED current | Line voltage when pressed |
|---|---|---|
| 220 Ω | 17 mA | 50 to 60 mV |
| 1 kΩ | 3.8 mA | 110 to 120 mV |
| 1.1 kΩ | 3.5 mA | 130 mV |
| 1.33 kΩ | 2.9 mA | does not work (line stays at 1.6 V) |

The cutoff is sharp, at about 3 to 3.5 mA of LED current. A Pico pin alone
(about 4.5 to 6 mA) leaves too little margin, so the transistor and 330 Ω stay.

### Choosing optocouplers

Screen a batch quickly: LED side 5 V through 1 kΩ, output side 5 V through
about 1 kΩ, and measure the output voltage with the LED on. Rank C units read
0.19 to 0.37 V in this test; a part near the minimum CTR reads well above 1 V.

## Perfboard

Once the breadboard tests confirm basic functionality, one will want to build
the circuit in a more permanent way. The author made this hand-drawn plan

![perfboard plan](images/plan.jpg)

and soldered on a 50 × 70 mm perfboard with 18 × 24 perforations as shown in these
pictures.

| Pico on the perfboard, alone | Pico on the perfboard, next to the Raspberry Pi 5 |
|---|---|
| ![Pico on the perfboard](images/perfboard.jpg) | ![Next to the Raspberry Pi 5](images/both.jpg) |

## The 492 drive

Each hand controller button is a plain switch between its own pin and a shared
common pin. The lines idle at +1.6 V (relative to common) and sink about 3.5 mA
when shorted. Measured behavior, which differs from the manual in places:

- **One direction pressed:** moves at the speed set by the G/S button on the drive box. It resets to 0.3x sidereal at every power-up.
- **Fast slew:** press one direction, then immediately the opposite one. The mount moves in the first direction, fast (about 0.1°/s). Pressing B then A moves in direction B. It engages instantly and ignores the G/S setting.
- **Releasing one of the two buttons first:** the mount keeps its direction but drops to the G/S speed. Release both at the same instant.
- **Axes:** only one axis moves at a time; pressing both axes stops both or accepts only the first.
- RA east and west rates differ slightly because tracking adds to or subtracts from the motion.

The recommended G/S speed is given in [use.md](use.md#gs-speed).

### Using the hand controller too

With a splitter, the hand controller and the optocouplers work in parallel. If
the hand controller holds one direction while the Pico holds the opposite one, the
drive sees a fast slew. An optional toggle switch in the +5 V feed to the four R3
resistors disables all remote moves and lets the hand controller take over.

## Adapting to another mount

The Losmandy 492-specific parts are:

- The 3D printed bracket
- The fast-slew sequence (press a direction, then the
  opposite one) and the channel and gap settings in the firmware config. 
- The optocoupler electronics.

For another mount, first measure on its control port: the idle voltage of each line, the
current when shorted to common, and whether a button is a plain switch to the common
pin. Then check the optocoupler margin (the table under [Circuit](#circuit)). Alternatively
you can use relays. This is the most important part, once that is done, a different
bracket and a different `SLEW` implementation for e.g. dedicated speed buttons would be
very easy to deal with.

## Pico firmware

You need a Pico 2 (RP2350). An original Pico would probably work, but is untested.

1. Flash MicroPython for the Pico 2 (RPI_PICO2 build, micropython.org).
2. `pip install mpremote pyserial` on the laptop.
3. From `pico/fw/`, copy the firmware (main.py last):
   ```
   mpremote cp slew.py :
   mpremote cp main.py :
   mpremote reset
   ```
4. Talk to it over USB: `python3 slewctl.py status` (port `-p /dev/ttyACM0` by default), or over the jumpers from the Pi:
   `python3 slewctl.py -p /dev/ttyAMA0 status` (see [the wiring notes](#connection-to-the-pi-usb-or-uart)).

**Updating later:** for 3 s after every boot the watchdog is not running and
Ctrl-C/mpremote works. Replug the Pico, then copy within 3 s. A Ctrl-C after
that releases the outputs and the watchdog resets the board 2 s later (by design).

## Raspberry Pi

Target: Raspberry Pi 5 (4 GB), headless, 64-bit Raspberry Pi OS Lite. Lite also
avoids a desktop file manager grabbing the camera.

### SD card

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

### Packages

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

## Connection to the Pi (USB or UART)

The firmware serves both links. USB needs only the cable. The UART uses three jumpers (about 8 cm is fine at 115200
baud) and has not been tried on the bench yet. Both boards use 3.3 V logic. **Never connect 5 V to a Pico data pin.**

| Pico 2 | Pi 5 40-pin header |
|---|---|
| GP16 (pin 21), UART0 TX | GPIO15 / RXD (pin 10) |
| GP17 (pin 22), UART0 RX | GPIO14 / TXD (pin 8) |
| GND (e.g. pin 23) | GND (e.g. pin 6) |

TX goes to RX and RX to TX. The two grounds must be joined. The pins can be changed with `SET uart_tx` and `SET uart_rx`.

**Power.** The perfboard has a 3-way jumper to select USB or UART operation (VBUS or VSYS). VBUS has 5 V only while USB
is plugged in, so without USB the Pico must be fed on **VSYS** (pin 39) and the R3 LED supply must come from VSYS too.
If the Pi's 5 V can reach VSYS while USB is also plugged in, the Pico datasheet calls for a series Schottky diode on
that external feed. The LED current from VSYS is a little lower than from VBUS; measure it (the drive needs more than
about 3.5 mA).

**Pi side.** Enable the serial hardware and disable the serial login console (`sudo raspi-config`, Interface Options,
Serial Port), add your user to the `dialout` group and reboot. On a Pi 5 the header UART is `/dev/ttyAMA0`;
`/dev/serial0` normally points to the separate debug connector. Then
`python3 pico/fw/slewctl.py -p /dev/ttyAMA0 status` should answer with `link=uart uart=ok`.
If there is no answer: swap TX and RX, check the ground jumper, and check that nothing else is using the port.

## Enclosure

A two-part 3D-printed case holding a Raspberry Pi 5 next to a 50 × 70 mm perfboard with two RJ12 sockets. Designed in Python with build123d.

![Finished box](images/box.jpg)

### Design highlights

- **Drop-in assembly:** the port openings are open at the top, so boards go straight down. Tongues on the lid close the gaps.
- **Easy-to-reach ports:** the walls are thinner at USB-C, micro-HDMI (1 mm) and USB-A (1.8 mm), so plugs seat properly.
- **Captive nuts:** the lid screws into M2.5 nuts, not into plastic, and nothing sticks out of the walls.
- **No supports:** print the box floor-down and the lid top-down.
- **Passive cooling:** made for a Pi with a large heat sink under light load. The lid has no vents, but there are plenty of other
  places for air to enter. The plan is to use it in freezing temperatures, so it should not be a problem anyway.

### Printing

In `3Dprint/double_box/`, `python box.py` creates `box.stl` and `lid.stl`. Add `-t` for small fit-test pieces instead, which are worth printing first on a different printer.
The author used an Anycubic Kobra 3 v2

| Box | Lid |
|---|---|
| ![Box in the slicer](images/box.png) | ![Lid in the slicer](images/lid.png) |

### Hardware

| Qty | Part | Use |
|---|---|---|
| 3 | M2.5 × 10 socket head screw | Lid |
| 4 | M2.5 × 16 screw | Pi 5 |
| 7 | M2.5 hex nut | 3 for the lid, 4 for the Pi |
| 4 | M2 screw (length to suit your standoffs) | [Perfboard](images/perfboard.jpg), from below |

### Assembly

Front is the RJ12 side; left and right are as seen from the front.

1. **Lid nuts first.** Slide a nut into each of the three slots: front middle, back left and back right. The boards block access later.
2. **Perfboard (left).** With its hex standoffs fitted, lower it in so the RJ12 sockets slide into their grooves. Fasten with M2 screws from underneath.
3. **Raspberry Pi 5 (right).** Fit the heat sink, then lower the board so the connectors drop into their openings.
4. **Fasten the Pi.** Put the nuts in the hex pockets under the box and drive the screws from above.
5. **Wire up** the two boards and check the connections.

![Open box with the boards](images/open.jpg)

6. **Close.** Lower the lid, guiding the tongues into the openings, and fit the three screws. Tighten gently.

![Lid](images/lid.jpg)

## Bracket

**Work in progress:** the bracket has not yet been updated for the enclosure as printed, and still uses a placeholder.

This is a parametric slide-on bracket that mounts the
Pi/Pico enclosures on the 492 drive's aluminium box. It produces two parts,
`bracket.stl` and `C-plate.stl` which need to be screwed together. It is
designed in Python using [build123d](https://build123d.readthedocs.io/en/latest/index.html)

```
pip install build123d
cd 3Dprint/492_attachment
make          # builds the parts and moves the STL files to your home directory
make test     # small slices for test fits, rather than the full parts
```

The box dimensions (127 × 25.4 mm) were measured on one unit and the fit is
loose enough for low temperatures; adjust the parameters at the top of
`bracket.py` for yours (using the tests for the purpose)
