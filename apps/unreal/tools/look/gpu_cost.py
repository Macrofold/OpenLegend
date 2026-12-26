"""Compare weather with the clear spells on both sides of it. Usage: gpu_cost.py FOLDER   (made by timing.sh)"""
import csv, statistics as st, sys
from pathlib import Path
def column(path, name):
    with path.open(encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f))
    head = rows[0]; at = head.index(name); out = []
    for row in rows[1:]:
        try: out.append(float(row[at]))
        except (ValueError, IndexError): break   # The engine repeats the header and adds a metadata line at the end.
    return out[2:]
files = sorted(Path(sys.argv[1]).glob("[0-9]*.csv")); seen = {}
for number, f in enumerate(files):
    gpu, frame = column(f, "GPUTime"), column(f, "FrameTime")
    seen[number] = (f.stem, st.median(gpu), st.quantiles(gpu, n=20)[18], st.median(frame), len(gpu))
    print(f"{f.stem:28} GPU median {seen[number][1]:6.2f} ms, 95% {seen[number][2]:6.2f}, frame {seen[number][3]:6.2f} ms, {len(gpu)} frames")
for kind in ("downpour", "blizzard", "lying_snow", "wet_sun"):
    if not any(name[0][3:].startswith(kind) for name in seen.values()): continue
    gaps = [seen[n][1] - (seen[n - 1][1] + seen[n + 1][1]) / 2 for n in seen if seen[n][0][3:].startswith(kind)]
    clear = [seen[n][1] for n in seen if seen[n][0][3:].startswith("clear_" + kind)]
    print(f"{kind}: median extra {st.median(gaps):+.2f} ms, pairs {' '.join(f'{g:+.2f}' for g in gaps)}; clear {min(clear):.2f} to {max(clear):.2f} ms")
