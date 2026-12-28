# AutomatedTelescope

## What it is

This repository is about building an inexpensive, DIY
remote-controlled, semi-automated astrophotography on a motorized but non-GoTo equatorial mount,
so imaging can be run from indoors on cold nights. It is designed for the
**Losmandy GM8 with the 492 drive**, and can be adapted to other motorized
mounts that accept direction commands as button (contact) closures, on a hand
controller or autoguider port.

## How it is achieved

A small computer at the telescope (a Raspberry Pi 5) takes the pictures
(with gphoto2 connecting to a camera), plate solves them (with ASTAP) and,
through a Raspberry Pi Pico wired to
the mount with four optocouplers, "presses" the mount's direction buttons for
timed intervals, basically providing some sort of auto-guide and some sort of
GoTo. The loop "solve, compute the position offset, send a timed pulse, solve again"
recenters a target, or hops to a
nearby one, from indoors. Imaging uses many short exposures stacked later, which
tolerate imperfect polar alignment (again, easing the setup on cold nights).
Strictly speaking the Pico is not needed, however (with its
lower level implementation and hardware watchdog) it provides a safety net
preventing the telescope from slewing at its faster rate on a computer freeze.

This is not a "proper" GoTo system. The mount has no encoders or limit switches, and its
fastest slew is about 0.1°/s, so crossing the sky takes many minutes. It is
meant for centering and small moves. An imaging device is required, and for now
the author uses a Nikon digital camera.

```
camera  -->  Raspberry Pi     -->  Raspberry Pico          -optocouplers->  mount drive
             gphoto2, ASTAP        timed presses, safety                    (hand controller can stay
                                                                            connected in parallel)
```

## Status

Work in progress.

- Done: circuit, perfboard/PCB, bench tests,
  Pico firmware v0.1 (not fully validated yet on the mount), Pi setup notes,
  design of the 3D-printed bracket.
- Done (checked with fake tools, not yet on the telescopes): Pi-side tools for capture, plate solving with an
  uncertain field of view, and Pi health monitoring (`pi/`), with tests (`tests/`).
- Planned: host-side calibration (speeds, fast-slew gap, channel mapping) and
  the plate-solve control loop; possibly an INDI/Ekos driver;
  perfboard enclosure; remote focuser. See the roadmap in
  [docs/handoff](docs/handoff/0_slew_controller_gm8_492.md).

## Getting started

1. Build the [circuit](docs/hardware.md) and check if it works on your mount controller.
2. Run the tests with the Pico's [bench tests](pico/test_pico/README.md).
3. Flash the [firmware](pico/pico_fw_v0.1/README.md) and run its first-run checklist.
4. Set up the [Pi](pi/README.md).
5. Connect the mount, Dec axis first, motors unloaded, and calibrate the channel
   mapping and the fast-slew gap.

## Adapting to another mount

The Losmandy 492-specific parts are:

- The 3D printed bracket
- The fast-slew sequence (press a direction, then the
  opposite one) and the channel and gap settings in the firmware config. 
- The optocoupler electronics.

For another mount, first measure on its control port: the idle voltage of each line, the
current when shorted to common, and whether a button is a plain switch to the common
pin. Then check the optocoupler margin ([docs/hardware.md](docs/hardware.md)). Alternatively
you can plan for relais. This is the most important part, once that is done, a different
bracket and a different `SLEW` implementation for e.g. dedicated speed buttons would be
very easy to deal with.

## Safety

There are no limit switches. Test with the motors unloaded, keep an eye on the
mount during first runs, and keep the firmware's `max_ms` limit low.

## Repository layout

| Path | Contents |
|---|---|
| [docs/hardware.md](docs/hardware.md) | Circuit, measured behavior of the 492 drive, notes for adapting to other mounts |
| [docs/handoff/](docs/handoff/) | Design decisions and roadmap, written as a briefing for continuing the work in a new session |
| [pico/](pico/) | Pico firmware (MicroPython) with its host tool, and bench tests for the circuit |
| [pi/](pi/) | Raspberry Pi setup and verification (camera, plate solver, Pico) |
| [tests/](tests/README.md) | Tests that need no hardware: firmware logic on a fake chip, and the Pi tools against fake `astap_cli`/`gphoto2` |
| [docs/STATUS.md](docs/STATUS.md) | What is verified, decisions taken, what is designed but not built, open questions |
| [3Dprint/](3Dprint/) | Parametric bracket that mounts the Pi/Pico enclosure on the 492 drive box |


## License

Apache License 2.0, see [LICENSE](LICENSE).
