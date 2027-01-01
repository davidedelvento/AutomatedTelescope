# Electronics to be built.

## Introduction

The whole point of this project is to have a computer control a motorized mount with a hand controller
or an autoguider port. The first step is to make sure that your mount can be driven with something
external. To maintain electrical separation one could use relays or optocouplers. The author choose
the latter, but the project can be easily modified to use the former. To accomplish that first step
the author used this circuit.

![single channel](../../pico/test_pico/1_first_test_optocoupler_breadboard.svg),

Obviously, per se this circuit does not have any functionality, since it simply replaces one button
from the hand controller with a switch in the breadboard. Electrically, though, the test is important,
to verify that optocoupler, transistor and resistances are adequately chosen for your hardware. The
values in the diagram worked fine in the author's Losmandy 492 mount drive.

As a second step, one needs make sure a computer GPIO output (not a switch) can drive the whole thing, and
to reduce the number of steps, let's also try all channels together.
The author choose a Raspberry Pico v2 to drives four optocouplers whose outputs act as extra buttons in
parallel with the hand controller, on the 492's HC/CCD jack (RJ-12).

This also worked fine:
![four channels with the Pico](../../pico/test_pico/2_four_channel_pico_optocoupler_breadboard_labeled.svg).

## Parts

- 1 Raspberry Pi Pico 2 (RP2350)
- 4 × 2N2222A
- 4 × optocoupler, Lite-On LTV-816 rank C (CTR 200 to 400%); the HCPL-817 / PC817 family is pin-compatible
- 4 × R1 1 kΩ, 4 × R2 5.1 kΩ, 4 × R3 330 Ω  (a more common 4.7 instead of 5.1 kΩ would work just fine)
- 1 × RJ-12 cable 
- 1 or 2 × RJ-12 sockets (the second is needed to keep the hand controller connected)
- alternatively to the second RJ-12 socket, one can use an RJ-12 splitter

Most of these are available at [Sparkfun](https://www.sparkfun.com/)

## Circuit (per channel)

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
  The first version used 10 kΩ; 5.1 kΩ passed the [bench tests](../../pico/test_pico/README.md) on the author's board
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

### PCB Perfboard version

Once the breadboard test confirm basic functionality, one will want to build
the circuit in a more permanent way. The author made this hand-drawn plan

![perfboard plan](plan.jpg)

and soldered on a 50 × 70 mm perfboard with 18 × 24 perforations as shown in these
pictures.

| Pico on the perfboard, alone | Pico on the perfboard, next to the Raspberry Pi 5 |
|---|---|
| ![Pico on the perfboard](perfboard.jpg) | ![Next to the Raspberry Pi 5](both.jpg) |


## The 492 drive

Each hand controller button is a plain switch between its own pin and a shared
common pin. The lines idle at +1.6 V (relative to common) and sink about 3.5 mA
when shorted. Measured behavior, which differs from the manual in places:

- **One direction pressed:** moves at the speed set by the G/S button on the drive box. It resets to 0.3x sidereal at every power-up.
- **Fast slew:** press one direction, then immediately the opposite one. The mount moves in the first direction, fast (about 0.1°/s). Pressing B then A moves in direction B. It engages instantly and ignores the G/S setting.
- **Releasing one of the two buttons first:** the mount keeps its direction but drops to the G/S speed. Release both at the same instant.
- **Axes:** only one axis moves at a time; pressing both axes stops both or accepts only the first.
- RA east and west rates differ slightly because tracking adds to or subtracts from the motion.

Recommended G/S speed for recentering is 2x to 4x, set by hand at the start of a session.

### Using the hand controller too

With a splitter, the hand controller and the optocouplers work in parallel. If
the hand controller holds one direction while the Pico holds the opposite one, the
drive sees a fast slew. An optional toggle switch in the +5 V feed to the four R3
resistors disables all remote moves and lets the hand controller take over.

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
