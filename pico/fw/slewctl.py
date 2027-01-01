#!/usr/bin/env python3
"""
slewctl.py - host-side test tool for the Pico slew controller.

    pip install pyserial
    python3 slewctl.py ping
    python3 slewctl.py status
    python3 slewctl.py get
    python3 slewctl.py set gap_ms 100
    python3 slewctl.py nudge E 1500          # direction or channel number, ms
    python3 slewctl.py slew N 1500           # fast move, uses configured gap
    python3 slewctl.py slew N 1500 20        # ... with a 20 ms gap override
    python3 slewctl.py stop
    python3 slewctl.py shell                 # interactive, sends keep-alives for you

Use  -p /dev/ttyACM1  if the Pico is not on /dev/ttyACM0. Over the UART jumper link
use the Pi serial device (e.g. -p /dev/ttyAMA0 on a Pi 5).

While a move is running the Pico stops it if it hears nothing for
host_timeout_ms (default 2 s), so this tool sends PING every 0.5 s while it
waits. Ctrl-C sends STOP.
"""

import argparse
import sys
import threading
import time

import serial


class SlewError(Exception):
    pass


class Slew:
    def __init__(self, port="/dev/ttyACM0", baud=115200):
        self.ser = serial.Serial(port, baud, timeout=0.2)
        self.ser.reset_input_buffer()
        self.events = []

    def close(self):
        self.ser.close()

    def send(self, line):
        self.ser.write((line.strip() + "\n").encode("ascii"))

    def readline(self):
        raw = self.ser.readline()
        if not raw:
            return None
        return raw.decode("ascii", "replace").strip()

    def command(self, line, timeout=3.0):
        """Send one command, return its OK/ERR reply line. DONE/READY lines
        that arrive meanwhile are kept in self.events."""
        self.send(line)
        is_ping = line.strip().upper().startswith("PING")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            r = self.readline()
            if r is None:
                continue
            if r == "OK PONG" and not is_ping:
                continue            # stray keep-alive reply
            if r.startswith("OK") or r.startswith("ERR"):
                return r
            self.events.append(r)
        raise SlewError("no reply to %r (is the firmware running?)" % line)

    def wait_done(self, max_s):
        """Wait for a DONE line, sending keep-alive PINGs every 0.5 s."""
        deadline = time.monotonic() + max_s
        next_ping = 0.0
        while time.monotonic() < deadline:
            for ev in list(self.events):
                if ev.startswith("DONE"):
                    self.events.remove(ev)
                    return ev
            now = time.monotonic()
            if now >= next_ping:
                self.send("PING")
                next_ping = now + 0.5
            r = self.readline()
            if r is None or r == "OK PONG":
                continue
            if r.startswith("DONE"):
                return r
            self.events.append(r)
        raise SlewError("timed out waiting for DONE")

    def move(self, line, expected_s, wait=True):
        """Run NUDGE/SLEW; returns (reply, done_line_or_None)."""
        reply = self.command(line)
        if not reply.startswith("OK") or not wait:
            return reply, None
        try:
            return reply, self.wait_done(expected_s + 5.0)
        except KeyboardInterrupt:
            print("\nCtrl-C: sending STOP")
            self.command("STOP")
            raise


def shell(dev):
    """Interactive mode: type protocol commands, keep-alives are automatic."""
    stop = threading.Event()

    def reader():
        while not stop.is_set():
            try:
                r = dev.readline()
            except Exception:
                return
            if r and r != "OK PONG":
                print("< " + r)

    def keepalive():
        while not stop.wait(0.5):
            try:
                dev.send("PING")
            except Exception:
                return

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=keepalive, daemon=True).start()
    print("Type commands (NUDGE E 1000, SLEW N 1500, STOP, STATUS, GET, SET k v). 'quit' exits.")
    try:
        while True:
            line = input("> ").strip()
            if line.lower() in ("quit", "exit"):
                break
            if line:
                dev.send(line)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        dev.send("STOP")
        time.sleep(0.2)
        stop.set()


def main():
    ap = argparse.ArgumentParser(description="Slew controller test tool")
    ap.add_argument("-p", "--port", default="/dev/ttyACM0",
                    help="serial device: /dev/ttyACM0 for USB, the Pi UART (see docs/software.md) for the jumper link")
    ap.add_argument("-b", "--baud", type=int, default=115200)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ping")
    sub.add_parser("status")
    sub.add_parser("stop")
    sub.add_parser("defaults")
    sub.add_parser("reboot")
    sub.add_parser("shell")
    g = sub.add_parser("get")
    g.add_argument("key", nargs="?")
    s = sub.add_parser("set")
    s.add_argument("key")
    s.add_argument("value")
    n = sub.add_parser("nudge")
    n.add_argument("target", help="N, S, E, W or channel 1-4")
    n.add_argument("ms", type=int)
    n.add_argument("--no-wait", action="store_true")
    w = sub.add_parser("slew")
    w.add_argument("target", help="direction to move: N, S, E, W (or its channel)")
    w.add_argument("ms", type=int, help="fast-phase duration after the opposite button closes")
    w.add_argument("gap_ms", type=int, nargs="?", help="override the configured A-to-B gap")
    w.add_argument("--no-wait", action="store_true")

    a = ap.parse_args()
    try:
        dev = Slew(a.port, a.baud)
    except serial.SerialException as e:
        sys.exit("cannot open %s: %s" % (a.port, e))

    try:
        if a.cmd == "shell":
            shell(dev)
            return 0
        if a.cmd == "nudge":
            reply, done = dev.move("NUDGE %s %d" % (a.target, a.ms), a.ms / 1000.0, not a.no_wait)
        elif a.cmd == "slew":
            gap = a.gap_ms if a.gap_ms is not None else 0
            line = "SLEW %s %d" % (a.target, a.ms)
            if a.gap_ms is not None:
                line += " %d" % a.gap_ms
            reply, done = dev.move(line, (a.ms + max(gap, 100)) / 1000.0, not a.no_wait)
        else:
            line = a.cmd.upper()
            if a.cmd == "get" and a.key:
                line += " " + a.key
            elif a.cmd == "set":
                line += " %s %s" % (a.key, a.value)
            reply, done = dev.command(line), None
        print(reply)
        if done:
            print(done)
        return 0 if reply.startswith("OK") else 1
    except SlewError as e:
        print("error: %s" % e)
        return 2
    except KeyboardInterrupt:
        return 130
    finally:
        dev.close()


if __name__ == "__main__":
    sys.exit(main())
