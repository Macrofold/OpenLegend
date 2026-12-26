"""Measure graphics cost on Windows for one build or two builds back-to-back in one session.

Usage:
  python -X utf8 win_timing.py NAME EXE [--rounds 3]
  python -X utf8 win_timing.py NAME BEFORE_EXE --after AFTER_EXE [--rounds 3]

Mirrors timing.sh's exact weather pairs (downpour, blizzard, lying_snow, wet_sun interleaved between
clear spells after a full PSO warm-up round) and summarizes with the shared gpu_cost.py.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

from win_env import KIT, PORT, default_app, work_dir
from win_take import port_busy, run_one_view, start_wsl_server, stop_wsl_server
import win_world

CLEAR = "cloud=.25 rain=0 snow=0 temperature=12 wind=1.5 windFrom=213 gust=0 fog=.075 storm=0 sight=.95 groundWet=0 snowCentimetres=0"
LOOK = {
    "downpour": "cloud=1 rain=1 snow=0 temperature=12 wind=9 windFrom=213 gust=.6 fog=.075 storm=1 sight=.85 groundWet=1 snowCentimetres=0",
    "blizzard": "cloud=1 rain=0 snow=1 temperature=-6 wind=15 windFrom=213 gust=.8 fog=.075 storm=0 sight=.45 groundWet=0 snowCentimetres=12",
    "lying_snow": "cloud=.5 rain=0 snow=0 temperature=-4 wind=2 windFrom=213 gust=0 fog=.075 storm=0 sight=.95 groundWet=0 snowCentimetres=26",
    "wet_sun": "cloud=.15 rain=0 snow=0 temperature=12 wind=2 windFrom=213 gust=0 fog=.075 storm=0 sight=.95 groundWet=1 snowCentimetres=0",
}
KINDS = ("downpour", "blizzard", "lying_snow", "wet_sun")


def write_timing_views(dest: Path, rounds: int) -> None:
    # Pin noon and explicit clear/weather fields so server clock & weather drift cannot skew long comparisons.
    lines = ["console DisableAllScreenMessages", "console ol.timeofday 12", "click 1146 145"]
    # Warm-up round compiles every pipeline before measurement starts.
    for k in KINDS:
        lines.extend([f"console ol.Weather off {LOOK[k]}", "wait 12"])
    lines.extend([f"console ol.Weather off {CLEAR}", "wait 12"])

    n = 0
    for k in KINDS:
        for r in range(rounds + 1):
            if r > 0:
                lines.extend([f"console ol.Weather off {LOOK[k]}", "wait 5", f"measure 6 {n:02d}_{k}_{r}.csv"])
                n += 1
                if r == 1:
                    lines.append(f"clean view_{k}.png")
            lines.extend([f"console ol.Weather off {CLEAR}", "wait 5", f"measure 6 {n:02d}_clear_{k}_{r}.csv"])
            n += 1
    lines.append("quit")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def summarize(folder: Path) -> tuple[str, dict[str, tuple[float, float, float]]]:
    text = subprocess.check_output(
        [sys.executable, "-X", "utf8", "-B", str(KIT / "gpu_cost.py"), str(folder)],
        text=True, encoding="utf-8",
    )
    (folder / "result.txt").write_text(text, encoding="utf-8")
    parsed: dict[str, tuple[float, float, float]] = {}
    for line in text.splitlines():
        m = re.match(r"^(\w+): median extra ([+-]?\d+\.\d+) ms,.*; clear (\d+\.\d+) to (\d+\.\d+) ms$", line)
        if m:
            parsed[m.group(1)] = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
    return text, parsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Run label; outputs land in WORK/frames/timing-NAME")
    parser.add_argument("app", type=Path, help="Client executable (Before when --after is also supplied)")
    parser.add_argument("--after", type=Path, help="Optional second executable to compare in the same server session")
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()

    work = work_dir()
    first_exe = args.app.resolve(strict=True)
    second_exe = args.after.resolve(strict=True) if args.after else None
    steps_file = work / "run" / f"timing-{args.name}.txt"
    write_timing_views(steps_file, args.rounds)

    if port_busy(PORT):
        sys.exit(f"Port {PORT} is already busy")

    out_a = work / "frames" / (f"timing-{args.name}-before" if second_exe else f"timing-{args.name}")
    out_b = work / "frames" / f"timing-{args.name}-after" if second_exe else None
    for d in (out_a, out_b):
        if d and d.exists():
            sys.exit(f"{d} already exists; choose a new name")

    start_wsl_server(f"timing-{args.name}-a")
    try:
        print(f"=== Timing {first_exe} ===", flush=True)
        run_one_view(
            first_exe, steps_file, out_a, work / "logs" / f"client-timing-{args.name}-a.log",
            fps=0, precache=True, prefs=None, width=1920, height=1080, timeout_sec=1800,
        )
        text_a, stats_a = summarize(out_a)
        print(text_a)
    finally:
        stop_wsl_server(f"timing-{args.name}-a")

    if second_exe and out_b:
        # Reset the disposable world (~6s) so Before and After measure identical Day 1 Hour 8 state
        # without server-clock drift or long-run autonomous NPC simulation errors.
        win_world.stop()
        win_world.start()
        start_wsl_server(f"timing-{args.name}-b")
        try:
            print(f"=== Timing {second_exe} ===", flush=True)
            run_one_view(
                second_exe, steps_file, out_b, work / "logs" / f"client-timing-{args.name}-b.log",
                fps=0, precache=True, prefs=None, width=1920, height=1080, timeout_sec=1800,
            )
            text_b, stats_b = summarize(out_b)
            print(text_b)

            comp_lines = [f"Comparison ({args.name}):", f"  Before: {first_exe}", f"  After:  {second_exe}"]
            for k in KINDS:
                if k in stats_a and k in stats_b:
                    ea, ca0, ca1 = stats_a[k]
                    eb, cb0, cb1 = stats_b[k]
                    clear_a = (ca0 + ca1) / 2
                    clear_b = (cb0 + cb1) / 2
                    comp_lines.append(
                        f"  {k:10} extra: {ea:+.2f} -> {eb:+.2f} ms ({eb - ea:+.2f}) | "
                        f"clear mid: {clear_a:.2f} -> {clear_b:.2f} ms ({clear_b - clear_a:+.2f})"
                    )
            summary = "\n".join(comp_lines) + "\n"
            (out_b / "comparison.txt").write_text(summary, encoding="utf-8")
            print(summary)
        finally:
            stop_wsl_server(f"timing-{args.name}-b")


if __name__ == "__main__":
    main()
