# AutomatedTelescope

## What it is

Doing long-exposure astrophotography in cold winter can be a challenge for
people like the author with bad tolerance for low temperatures.
Accurate polar alignment, autoguide and
short exposure stacking in tools like [Siril](https://siril.org/)
help, but the author desired more. In particular, he wanted autoguiding
without too much additional equipment and additional
automation to be able to stay warm during most of the imaging sessions.

### In more details

This repository is about building an inexpensive, DIY
remote-controlled, semi-automated **astrophotography** on a motorized but
non-GoTo equatorial mount,
so imaging can be run from indoors on cold nights. It is designed for the
*Losmandy GM8 with the 492 drive*, but can be adapted to other motorized
mounts that accept direction commands as button (contact) closures, on a hand
controller or autoguider port.

Polar alignment is redone each night and is inaccurate, so there will be
relatively short exposures, many frames, to be stacked in Siril, recentered
as needed with plate solving.

### Who is this for?

People who enjoy building things (both hardware and software), automating
as much as possible of the repetitive part of imaging, and take delight
in the end results (both of what they put together, and the beauty of
the resulting images)

## How it is achieved

A small computer at the telescope (a Raspberry Pi 5; a NUC should also work but is untested) takes the pictures
(with gphoto2 connecting to a camera), plate solves them (with ASTAP;
StellarSolver is a possible alternative, not yet supported) and, through a Raspberry Pi Pico wired to
the mount with four optocouplers, "presses" the mount's direction buttons for
timed intervals, basically providing some sort of auto-guide and some sort of
GoTo. The loop "solve, compute the position offset, send a timed pulse, solve again"
recenters a target, or hops to a
nearby one, from indoors. Imaging uses many short exposures stacked later, which
tolerate imperfect polar alignment (again, easing the setup on cold nights).
Strictly speaking the Pico is not needed, however (with its
lower level implementation and hardware watchdog) it provides a safety net:
it releases the buttons if the computer freezes, so the telescope does not keep slewing.

This is not a "proper" GoTo system. The mount has no encoders or limit switches, and its
fastest slew is about 0.1°/s, so crossing the sky takes many minutes. It is
meant for centering and small moves. An imaging device is required, but people
interested in astrophotography have that! A separate autoguiding imaging device
is not needed. For now the author uses a Nikon digital camera, but anything supported
by `gphoto2` will work.

```
camera  -->  Raspberry Pi     -->  Raspberry Pi Pico       -optocouplers->  mount drive
             gphoto2, ASTAP        timed presses, safety                    (hand controller can stay
                                                                            connected in parallel)
```

## Status

Work in progress.

- Working: the perfboard circuit, the Pico firmware moving the mount over USB, and the printed enclosure.
- Not tried on hardware: the UART link, and most of the Pi tools on the telescopes.
- To do: update the bracket, calibration, the plate-solve loop (maybe an INDI/Ekos driver), a remote focuser.

Details are in [STATUS](docs/STATUS.md).

## Documentation

To build one, read in this order. Start the [breadboard tests](docs/test.md) before soldering.

| Read | To |
|---|---|
| [Electronics](docs/hardware.md) | choose parts, build the circuit, wire it, adapt to another mount |
| [Tests](docs/test.md) | check each stage, before connecting the mount |
| [Software](docs/software.md) | set up the Pico and the Raspberry Pi |
| [Enclosure](docs/enclosure.md) | print the case and bracket |
| [Use](docs/use.md) | run a session, **including safety** |

Also: [Reference](docs/reference.md) (drive behavior, protocol, settings) and [Status](docs/STATUS.md) (what works and
what is planned). Code is in [pico/](pico/README.md), [pi/](pi/README.md) and [tests/](tests/README.md); printed parts
are in [3Dprint/](3Dprint/README.md).

## License

Apache License 2.0, see [LICENSE](LICENSE).
