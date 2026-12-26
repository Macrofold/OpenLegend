"""Upload a finished folder of project-authored evidence privately to S3 through WSL2 Ubuntu.

Usage:
  python -X utf8 win_upload.py FOLDER ASSET_ID "TITLE"

Runs the shared study_manifest.py and pnpm assets prepare/initialize/approve/publish in WSL2
Ubuntu (where the AWS openlegend sign-in and RDS certificate live), then writes the verified
index file into art-direction/studies/ASSET_ID/ASSET_ID.index.json in the Windows checkout.
Private only; never upload pictures of other games.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

from win_env import KIT, REPO, run_wsl, win_to_wsl_path, work_dir


def main() -> None:
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    work = work_dir()
    folder = Path(sys.argv[1]).resolve(strict=True)
    asset = sys.argv[2]
    title = sys.argv[3]

    commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    uploads = work / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    manifest = uploads / f"{asset}.manifest.json"
    index_win = REPO / "art-direction" / "studies" / asset / f"{asset}.index.json"
    index_win.parent.mkdir(parents=True, exist_ok=True)

    wsl_folder = win_to_wsl_path(folder)
    wsl_manifest = win_to_wsl_path(manifest)
    wsl_ref = win_to_wsl_path(work / "run" / f"{asset}.reference.json")
    wsl_log = win_to_wsl_path(work / "logs" / f"upload-{asset}.log")

    if not manifest.is_file():
        subprocess.run(
            [sys.executable, "-X", "utf8", "-I", str(KIT / "study_manifest.py"),
             str(folder), asset, title, commit, str(manifest)],
            check=True, timeout=300,
        )
        run_wsl(
            f"""
unset PGPORT
cd "$WSL_REPO"
WHERE=(--manifest "{wsl_manifest}" --boundary art-studies --domain curated-private)
{{ pnpm -s assets prepare "${{WHERE[@]}}" && pnpm -s assets initialize "${{WHERE[@]}}" && \\
   pnpm -s assets approve "${{WHERE[@]}}" --use private-study,offline,recovery --evidence "project-authored-{asset}"; }} > "{wsl_log}" 2>&1 || \\
   {{ tail -10 "{wsl_log}" >&2; mv "{wsl_manifest}" "{wsl_manifest}.failed-$(date +%s)"; exit 1; }}
""",
            timeout=600,
        )

    run_wsl(
        f"""
unset PGPORT
cd "$WSL_REPO"
WHERE=(--manifest "{wsl_manifest}" --boundary art-studies --domain curated-private)
pnpm -s assets publish "${{WHERE[@]}}" --operation "{asset}" --source-root "{wsl_folder}" >> "{wsl_log}" 2>&1 || {{ tail -10 "{wsl_log}" >&2; exit 1; }}
pnpm -s assets prepare "${{WHERE[@]}}" > "{wsl_ref}" 2>> "{wsl_log}"
""",
        timeout=3600,
    )

    data = json.loads(manifest.read_text(encoding="utf-8"))
    prepared = (work / "run" / f"{asset}.reference.json").read_text(encoding="utf-8")
    m = re.search(r'"manifestSha256"\s*:\s*"([0-9a-f]{64})"', prepared)
    if not m:
        sys.exit(f"Could not find manifestSha256 in {work / 'run' / f'{asset}.reference.json'}")
    index_obj = {"release": {**data["identity"], "manifestSha256": m.group(1)}, "files": data["files"]}
    index_win.write_text(json.dumps(index_obj, indent=2) + "\n", encoding="utf-8")
    print(f"{len(data['files'])} files are in S3; index written to {index_win}")


if __name__ == "__main__":
    main()
