# Electronics

[Parts](#parts) · [Circuit](#circuit) · [Perfboard](#perfboard) · [Pico to Pi](#wiring-the-pico-to-the-pi) · [Other mounts](#adapting-to-another-mount)

Four optocouplers act as extra buttons, in parallel with the hand controller, on the 492’s HC/CCD jack (RJ-12). They
keep the mount electrically separate from the computer; relays would also work. Before soldering, run the
[breadboard tests](test.md#1-one-channel-with-a-switch).
Their diagrams are drawn by [images/breadboard.py](images/breadboard.py).

## Parts

- 1 Raspberry Pi Pico 2 (RP2350)
- 4 × 2N2222A
- 4 × optocoupler, Lite-On LTV-816 rank C (CTR 200 to 400%); the HCPL-817 / PC817 family is pin-compatible
- 4 × R1 1 kΩ, 4 × R2 5.1 kΩ, 4 × R3 330 Ω  (a more common 4.7 instead of 5.1 kΩ would work just fine)
- 1 × RJ-12 cable 
- 1 or 2 × RJ-12 sockets (the second is needed to keep the hand controller connected)
- alternatively to the second RJ-12 socket, one can use an RJ-12 splitter

Most of these are available at [Sparkfun](https://www.sparkfun.com/)

## Circuit

Each of the four channels:

- Pico GPIO, through R1 (1 kΩ), to the transistor base. R2 (5.1 kΩ) from base to emitter. Emitter to Pico GND.
- Transistor collector to the optocoupler LED cathode (pin 2).
- Pico VBUS or VSYS (5 V) through R3 (330 Ω) to the LED anode (pin 1). The LED gets about 11 mA. VBUS is preferable because
  it provides slightly more voltage, however it can be used only if the Pico is powered via the USB connector.
- Optocoupler collector (pin 4) to the channel's direction pin on the jack. The emitters (pin 3) of all four go to the jack's common pin.
- The mount side shares no ground or supply with the Pico side; keep a physical gap on a perfboard.
- Default GPIOs are GP2 to GP5. Find which channel goes to which jack pin by trial, and set it in the
  [firmware config](reference.md#settings).

### R2 must be 8.2 kΩ or lower

RP2350 erratum E9: a pin driven high and then released can stay near 2 V if its pull-down is weak. The transistor, and
so the mount’s button, could then stay on after a watchdog reset, which is exactly what the Pico is there to prevent.
Raspberry Pi’s workaround is an external pull-down of 8.2 kΩ or less. The author first used 10 kΩ; 5.1 kΩ passes the
[bench tests](test.md#2-four-channels-with-the-pico). Whether a board is affected depends on the chip stepping (not checked).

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

## Perfboard

The author’s hand-drawn plan, built on a 50 × 70 mm board with 18 × 24 holes:

![perfboard plan](images/plan.jpg)

| Pico on the perfboard | Next to the Raspberry Pi 5 |
|---|---|
| ![Pico on the perfboard](images/perfboard.jpg) | ![Next to the Raspberry Pi 5](images/both.jpg) |

### Using the hand controller too

With a second RJ-12 socket or a splitter, the hand controller stays connected. If it holds one direction while the Pico
holds the opposite one, the drive sees a fast slew. An optional toggle switch in the 5 V feed to the four R3 resistors
disables all remote moves.

## Wiring the Pico to the Pi

Use either a USB cable (data and power) or four jumpers: power, ground and two UART lines (about 8 cm is fine). The UART
has **not been tried on hardware yet**.

| Pico 2 | Pi 5 40-pin header |
|---|---|
| VSYS (pin 39) | 5 V (pin 2 or 4) |
| GND (e.g. pin 23) | GND (e.g. pin 6) |
| GP16 (pin 21), TX | GPIO15, RXD (pin 10) |
| GP17 (pin 22), RX | GPIO14, TXD (pin 8) |

The data pins use 3.3 V: **never connect 5 V to one.**

**Power.** A 3-way jumper on the perfboard selects USB or UART operation (VBUS or VSYS). VBUS has 5 V only while USB is
plugged in, so with jumpers the R3 supply must come from VSYS too. If a USB cable may be plugged in while the Pi’s 5 V
is connected to VSYS, put a Schottky diode in that wire (anode to the Pi, stripe to VSYS), as the Pico datasheet advises.
Otherwise USB can feed power back into the Pi. VSYS gives a little less LED current than VBUS: check that it stays well
above 3.5 mA.

Then set up the [serial port on the Pi](software.md#uart-link).

## Adapting to another mount

Specific to the 492 are the optocoupler values, the fast-slew sequence (with its channel and gap settings) and the
printed bracket.

For another mount, first measure its control port: the idle voltage of each line, the current when shorted to common,
and whether a button is a plain switch to the common pin. Then check the [LED current needed](#why-the-transistor-stage),
or use relays. This is the important part. After it, a different bracket or `SLEW` command (for example, for dedicated
speed buttons) is easy.
