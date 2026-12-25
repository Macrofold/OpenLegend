#!/usr/bin/env python3
"""Drive a private offscreen copy of a trusted Mac Development package through Slate."""

import argparse
import math
import mmap
import plistlib
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from package import tool_environment


BUNDLE_ID = "com.YourCompany.OpenLegend"


def background_copy(app, root, offline_audio):
    """Clone the local package and sign it with macOS activation prohibited before launch."""
    metadata = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if metadata.get("CFBundleExecutable") != "OpenLegend" or metadata.get("CFBundleIdentifier") != BUNDLE_ID:
        raise ValueError("Expected the local Mac OpenLegend.app.")
    # Older packages lack the virtual cursor and cannot acknowledge input.
    with (app / "Contents/MacOS/OpenLegend").open("rb") as binary, mmap.mmap(
        binary.fileno(), 0, access=mmap.ACCESS_READ
    ) as data:
        if data.find("OpenLegendPlaytest=".encode("utf-16-le")) < 0:
            raise ValueError("Rebuild the Mac Development package with playtest support.")
        if offline_audio and any(
            data.find((name + "\0").encode("utf-16-le")) < 0
            for name in ("NonRealtimeAudio", "NonRealtimeAudioRenderer")
        ):
            raise ValueError("Offline mixing requires a UE 5.9 Mac Development build.")
    target = root / "OpenLegend.app"
    subprocess.run(["cp", "-cR", app, target], check=True)
    info = target / "Contents/Info.plist"
    metadata["LSBackgroundOnly"] = True
    info.write_bytes(plistlib.dumps(metadata))
    subprocess.run(["codesign", "--force", "--sign", "-", "--preserve-metadata=entitlements", target], check=True)
    subprocess.run(["codesign", "--verify", "--strict", target], check=True)
    return target / "Contents/MacOS/OpenLegend"


def receive(channel, game, timeout):
    end = time.monotonic() + timeout
    while True:
        try:
            return channel.recv(256).decode()
        except TimeoutError:
            if game.poll() is not None:
                raise RuntimeError(f"The game exited with status {game.returncode}.")
            if time.monotonic() >= end:
                raise TimeoutError("The game did not respond. Check its log.")


def interact(channel, game, profile):
    def event(line):
        payload = line.encode()
        if b"\0" in payload or not 0 < len(payload) < 2048:
            raise ValueError("Send one short input at a time.")
        channel.send(payload)
        # A 6016 × 3384 readback and lossless PNG write can take over 20 s
        # on unified memory. Ordinary controls retain the shorter deadline.
        if receive(channel, game, 75 if line in ("frame", "raw") else 20) != "ok":
            raise ValueError(f"Rejected input {line.split(' ', 1)[0]}")

    print(f"Ready. PID {game.pid}. Type help for commands.", flush=True)
    for line in sys.stdin:
        line = line.rstrip("\n")
        op, _, value = line.partition(" ")
        if not op:
            continue
        if op == "quit":
            break
        if op == "help":
            print("click|right|double|move X Y, scroll DELTA, down|up|press KEY, "
                  "text STRING, focus off|on, wait SECONDS, frame [PATH], raw PATH, quit", flush=True)
            continue
        if op == "wait":
            seconds = float(value)
            if not math.isfinite(seconds) or seconds < 0:
                raise ValueError("Wait requires a finite, nonnegative duration.")
            try:
                status = game.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise RuntimeError(f"The game exited during wait with status {status}.")
        elif op == "frame":
            event("frame")
            shutil.copyfile(profile / "frame.png", value or "frame.png")
        elif op == "raw":
            if not value or Path(value).exists():
                raise ValueError("Supply a new output file for each raw frame.")
            event("raw")
            shutil.move(profile / "frame.bgra", value)
        elif op in ("press", "click", "right", "double"):
            if op != "press":
                event("move " + value)
                value = "LeftMouseButton" if op != "right" else "RightMouseButton"
            event("down " + value)
            event("up " + value)
            if op == "double":
                event("double " + value)
                event("up " + value)
        else:
            event(line)
        print("ok", op, flush=True)
    # An isolation failure can close the game with status zero. Require its acknowledgement.
    event("quit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("--port", type=int, default=3210)
    parser.add_argument("--world", default="ue-preview")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--offline-audio", action="store_true",
                        help="Exercise UE 5.9's software mixer without an output device.")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.world) or not 1 <= args.port <= 65535:
        parser.error("Expected a world ID and a valid local port.")
    if args.width <= 0 or args.height <= 0:
        parser.error("Specify positive pixel dimensions.")
    sandbox = Path.home() / "Library/Containers" / BUNDLE_ID / "Data/tmp"
    with tempfile.TemporaryDirectory(prefix="ol-play-") as work:
        exe = background_copy(args.app.resolve(strict=True), Path(work), args.offline_audio)
        sandbox.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="playtest-", dir=sandbox) as directory:
            run_game(args, exe, Path(directory))


def run_game(args, exe, profile):
    parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    with parent, child:
        parent.settimeout(0.25)
        command = [
            exe, "-windowed", f"-ResX={args.width}", f"-ResY={args.height}", "-ForceRes",
            "-RenderOffScreen", "-MetalOffscreenOnly", "-UseInProcessClipboard",
            "-NonRealtimeAudio" if args.offline_audio else "-nosound",
            "-nosplash", "-unattended", "-nocrashreports", "-nohighdpi",
            "-ExecCmds=t.MaxFPS 15,r.ScreenPercentage 100", f"-UserDir={profile}",
            f"-abslog={profile}/game.log", f"-OpenLegendPlaytest={child.fileno()}",
            f"-OpenLegendOrigin=http://127.0.0.1:{args.port}", f"-OpenLegendWorld={args.world}",
        ]
        game = subprocess.Popen(command, env=tool_environment(), pass_fds=(child.fileno(),),
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        child.close()
        try:
            ready = receive(parent, game, 75)
            actual = subprocess.check_output(["ps", "-p", str(game.pid), "-o", "comm="], text=True).strip()
            if ready != f"ready {game.pid} {args.width} {args.height}" or Path(actual).resolve() != exe.resolve():
                raise RuntimeError("Could not confirm the game process and viewport size. Check the build and log.")
            interact(parent, game, profile)
        except BaseException:
            if game.poll() is None:
                try:
                    parent.send(b"quit")
                except OSError:
                    pass
            raise
        finally:
            try:
                game.wait(timeout=12)
            except subprocess.TimeoutExpired:
                game.kill()
                game.wait()
            if (profile / "game.log").exists():
                shutil.copyfile(profile / "game.log", "playtest.log")
        if game.returncode:
            raise RuntimeError(f"Game exited with status {game.returncode}.")


if __name__ == "__main__":
    # Let cancelled runs release the child, private profile and signed copy too.
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("playtest-mac: cancelled")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"playtest-mac: {error}")
