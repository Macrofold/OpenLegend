#!/usr/bin/env python3
"""Run the client in the background through a file of operations. Usage, normally through take.sh:
  client.py APP VIEWS OUT PORT

Wraps ../playtest-mac.py without changing it, so its own operations (frame, click, press, move, wait, quit ...) work too.
Picture and film names are inside OUT. Lines that start with # are notes. Added here:
  console COMMAND       run one Unreal console command now, e.g. console ol.timeofday 23
  clean NAME.png        save the picture without the interface (frame NAME.png includes it)
  film N PREFIX [CMD]   run CMD and save every one of the next N drawn pictures: for lightning, which lasts under 0.4 s
  walk KEY METRES       hold W, A, S or D until the player has moved that far (at most 60 s)
  until SECOND [EARLY]  wait until the served game clock is EARLY real seconds before that game second
  flash [EARLY]         wait until EARLY game seconds (default 60) before the next announced flash
  measure SECONDS NAME  record the engine's own frame timers for that long into a CSV (column GPUTime, milliseconds)
  state                 print the served clock, weather and player position
Set FPS=N to change the driver's limit of 15 pictures a second (0 = no limit), PRECACHE=1 to keep Unreal's advance
shader compiling, PREFS='{"Interface.ReduceMotion":"true"}' to try a player preference in this run only.

Learned the hard way:
  Typed text never reaches Unreal's console in the background driver, and startup commands run before the world exists.
  So one unused key is bound, on the command line, to a file of commands, and `console` rewrites that file.
  The game shows the world only when every graphics pipeline is compiled, and its showcase script gives up after 90 s.
  Without advance compiling, pipelines are made when first drawn: settled pictures are the same, the first ones stutter.
  Only one client may run on a Mac at a time (apps/unreal/README.md), so this waits for any other to close.
"""
import importlib.util, json, os, shutil, subprocess, sys, time
from pathlib import Path

tools = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tools))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("playtest_mac", tools / "playtest-mac.py")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)

app, commands, out, port = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), int(sys.argv[4])
# Sign in and wait for the world, then hold still while the operations run.
SETUP = {"steps": [{"op": "wait_mutable", "timeoutSec": 60}, {"op": "wait_frames", "frames": 30}, {"op": "tier", "highLumen": True},
                   {"op": "wait_frames", "frames": 45}, {"op": "screenshot", "path": "ready.png", "showUI": False},
                   {"op": "wait_frames", "frames": 100000000}]}
sys.argv = [sys.argv[0], app, "--port", str(port)]

def served():
    """The served world, read by a second tab that never takes control."""
    if not served.tab:
        sys.path.insert(0, str(Path(__file__).parent))
        from served import Tab
        served.tab = Tab(port)
    return served.tab.state()
served.tab = None
def others():
    names = subprocess.run(["ps", "-axo", "pid=,comm="], capture_output=True, text=True, check=True).stdout
    return [row for row in names.splitlines() if row.endswith("OpenLegend.app/Contents/MacOS/OpenLegend")]
def slot():
    """Wait for any other client on this Mac to close, up to CLIENT_WAIT seconds (default 45 minutes). Never close it."""
    begun, patience = time.monotonic(), float(os.environ.get("CLIENT_WAIT", 2700))
    while running := others():
        if time.monotonic() - begun > patience: sys.exit("client: another client is still running:\n" + "\n".join(running))
        time.sleep(5)
popen = subprocess.Popen
def launch(command, *a, **k):
    client = isinstance(command, list) and any(str(c).startswith("-OpenLegendPlaytest=") for c in command)
    if client:
        for i, c in enumerate(command):
            if str(c).startswith("-ExecCmds="):
                value = str(c)
                command[i] = value.replace("t.MaxFPS 15", f"t.MaxFPS {os.environ.get('FPS', 15)}")
        if not os.environ.get("PRECACHE"): command.append("-ini:Engine:[SystemSettings]:r.PSOPrecaching=0")
        profile = launch.profile = Path(next(str(c)[9:] for c in command if str(c).startswith("-UserDir=")))
        # Unreal only runs command files whose path contains "Binaries".
        (profile / "Binaries").mkdir(); (profile / "clean").mkdir()
        # PREFS='{"Interface.ReduceMotion":"true"}' seeds this run's own throwaway preferences, never the player's.
        if prefs := os.environ.get("PREFS"):
            (profile / "Saved").mkdir(exist_ok=True)
            (profile / "Saved/OpenLegendPreferences.json").write_text(prefs)
        # No spaces: Unreal's Mac launcher re-quotes any argument that has one. (A saved Input.ini is deleted at startup.)
        command += [f'-ini:Input:[/Script/{c}]:+DebugExecBindings=(Key={key},Command="exec/{str(profile).lstrip("/")}/Binaries/{file}.txt")'
                    for c in ("Engine.PlayerInput", "EnhancedInput.EnhancedPlayerInput")
                    for key, file in ((KEY, "console"), (SHOT_KEY, "shot"))]
        shots = launch.shots = profile / "shots"; shots.mkdir()
        steps = [{**step, "path": str(shots / step["path"])} if "path" in step else step for step in SETUP["steps"]]
        (profile / "script.json").write_text(json.dumps({"steps": steps, "receipt": str(shots / "receipt.json")}))
        command.append(f"-OpenLegendShowcaseScript={profile}/script.json")
        # Wait here, not earlier: the app is already copied and signed, so the client starts the moment the slot is ours.
        slot()
    return popen(command, *a, **k)
driver.subprocess.Popen = launch
KEY, SHOT_KEY = "ScrollLock", "Pause"

receive = driver.receive
# The driver allows 75 s to start and 20 s to answer. A heavily loaded Mac exceeds both while the world loads.
driver.receive = lambda channel, game, timeout: receive(channel, game, 300)

class Lines:
    """Pass the driver's own operations through, and carry out `console` and `clean`."""
    def __init__(self, source): self.source, self.shots = source, 0
    def run(self, command):
        (launch.profile / "Binaries/console.txt").write_text(command + "\n")
        yield f"press {KEY}\n"
        yield "wait 0.4\n"
    def shoot(self):
        """Ask for one frame without the interface: the game draws it on its next frame."""
        self.shots += 1
        made = launch.profile / f"clean/{self.shots}.png"
        (launch.profile / "Binaries/shot.txt").write_text(f"shot filename={made} -nosuffix\n")
        yield f"down {SHOT_KEY}\n"
        self.made = made
    def keep(self, made, path):
        size, end = -1, time.monotonic() + 90
        while not made.exists() or made.stat().st_size != size or not size:
            if time.monotonic() > end: raise RuntimeError(f"No clean frame for {path}.")
            size = made.stat().st_size if made.exists() else -1
            time.sleep(0.5)
        Path(path).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(made, path)
        print("ok clean", path, flush=True)
    def loaded(self):
        """Wait for the setup script's ready.png: the world is on screen."""
        begun = time.monotonic()
        while not (launch.shots / "ready.png").exists():
            if (launch.shots / "receipt.json").exists() or time.monotonic() - begun > 400:
                raise RuntimeError("The world did not appear in time.")
            time.sleep(1)
    def __iter__(self):
        self.loaded()
        for line in self.source:
            op, _, value = line.strip().partition(" ")
            if op == "console":
                yield from self.run(value)
            elif op == "clean":
                yield from self.shoot()
                yield f"up {SHOT_KEY}\n"
                self.keep(self.made, out / value)
            elif op == "frame":
                (out / value).parent.mkdir(parents=True, exist_ok=True)
                yield f"frame {out / value}\n"
            elif op == "film":
                count, prefix, *command = value.split(" ", 2); prefix = out / prefix
                (launch.profile / "Binaries/console.txt").write_text("\n".join([f"r.DumpingMovie {count}", *command]) + "\n")
                seen = set(launch.profile.rglob("MovieFrame*.png")); begun = time.time()
                yield f"press {KEY}\n"
                size, end = -1, time.monotonic() + 30 + 3 * int(count)
                while True:
                    files = sorted(set(launch.profile.rglob("MovieFrame*.png")) - seen)
                    total = sum(f.stat().st_size for f in files)
                    if len(files) >= int(count) and total == size: break
                    if time.monotonic() > end:
                        print(f"only {len(files)} of {count} frames were written", flush=True); break
                    size = total; time.sleep(0.5)
                Path(prefix).parent.mkdir(parents=True, exist_ok=True)
                for number, file in enumerate(files, 1): shutil.copy2(file, f"{prefix}{number:03}.png"); file.unlink()
                print("ok film", prefix, "frames written after", " ".join(f"{Path(f'{prefix}{n:03}.png').stat().st_mtime - begun:.2f}" for n in range(1, len(files) + 1)), flush=True)
            elif op == "walk":
                key, metres = value.split()
                spot = lambda: served()["player"]["position"]
                start, end = spot(), time.monotonic() + 60
                far = 0
                yield f"down {key}\n"
                while far < float(metres) and time.monotonic() < end:
                    time.sleep(0.2); now = spot(); far = ((now["x"] - start["x"]) ** 2 + (now["z"] - start["z"]) ** 2) ** .5
                yield f"up {key}\n"
                print(f"ok walk {key}: {far:.1f} m from {start} to {now}", flush=True)
            elif op == "until":
                second, early = (*map(float, value.split()), 0)[:2]
                while True:
                    began = time.monotonic(); clock = served()["clock"]; asked = time.monotonic() - began
                    if clock["paused"]: raise RuntimeError(f"The world is paused at {clock['seconds']}, before {second}.")
                    # No allowance for the reading time: a busy server runs far slower than its nominal rate.
                    left = (second - clock["seconds"]) / clock["baseRatio"] / clock["speed"] - early
                    if left <= 0.05: break
                    time.sleep(left if left < 3 else left / 2)
                print(f"ok until {second:.0f}: game second {clock['seconds']} (reading it took {asked:.2f} s) at {time.strftime('%T')}", flush=True)
            elif op == "flash":
                # Wait until EARLY game seconds before the next flash the server has announced.
                while True:
                    clock = served()["clock"]; now = clock["seconds"]
                    if clock["paused"]: raise RuntimeError(f"The world is paused at {now}.")
                    coming = [f["at"] for f in clock["weather"]["lightning"] if f["at"] > now + 5]
                    if coming and min(coming) - now <= float(value or 60): break
                    time.sleep(0.2)
                print(f"ok flash: game second {now:.0f}, the flash is at {min(coming):.0f}, {time.strftime('%T')}", flush=True)
            elif op == "measure":
                seconds, path = value.split(" ", 1); path = out / path
                name = path.name
                # "startfile" only names the file; "start" begins the recording.
                yield from self.run(f"csvprofile startfile={name}\ncsvprofile start")
                yield f"wait {seconds}\n"
                yield from self.run("csvprofile stop")
                end = time.monotonic() + 30; found = []
                while time.monotonic() < end and not (found := [f for f in launch.profile.rglob(name) if f.stat().st_size]): time.sleep(0.5)
                if not found: raise RuntimeError(f"The engine wrote no timing file {name}.")
                time.sleep(1); path.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(found[0], path)
                print("ok measure", path, "load", " ".join(f"{x:.0f}" for x in os.getloadavg()), flush=True)
            elif op == "state":
                now = served(); clock = now["clock"]
                print("state", time.strftime("%T"), json.dumps({k: clock.get(k) for k in ("seconds", "day", "hour", "speed", "paused", "weather")}),
                      now["player"]["position"], "controlling elsewhere", now["access"]["controlledElsewhere"], flush=True)
            elif op and not op.startswith("#"):
                yield line
sys.stdin = Lines(commands.open())
for sig in (driver.signal.SIGHUP, driver.signal.SIGTERM): driver.signal.signal(sig, driver.signal.default_int_handler)
try: driver.main()
except KeyboardInterrupt: sys.exit("client: cancelled")
except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error: sys.exit(f"client: {error}")
