"""Thin, shell-safe CLI runner for Higgsfield 2D and Direct Meshy 3D garment jobs.

Runs in WSL/Linux Python (no external dependencies required). Handles:
  - Reading prompts from `.prompt.txt` files without shell-quoting bugs
  - Capturing exact job JSON receipts and downloading outputs immediately
  - Checking account balance before/after paid calls
  - Guarding all output paths outside Git via `scripts/asset_workspace.py`
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from asset_workspace import external_output  # noqa: E402


def _env() -> dict[str, str]:
    env = dict(os.environ)
    extra = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    cur = env.get("PATH", "")
    existing = cur.split(os.pathsep) if cur else []
    parts = [p for p in extra if p not in existing]
    if parts:
        env["PATH"] = os.pathsep.join(parts + existing)
    return env


def _safe_meshy_balance(raw: str):
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and isinstance(parsed.get("result"), dict):
            return parsed["result"].get("body", parsed)
        return parsed
    except Exception:
        return raw[:400]


def _run(cmd: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, env=_env(), timeout=timeout)


def _extract_urls(obj) -> list[str]:
    preferred: list[str] = []
    fallback: list[str] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            # Prefer full-resolution result_url over compressed min_result_url thumbnails
            if isinstance(node.get("result_url"), str) and node["result_url"].startswith(("http://", "https://")):
                preferred.append(node["result_url"])
            for k, v in node.items():
                if k == "result_url":
                    continue
                if isinstance(v, str) and v.startswith(("http://", "https://")):
                    if k == "min_result_url":
                        fallback.append(v)
                    elif any(tok in k.lower() for tok in ("url", "image", "output", "result", "model")):
                        preferred.append(v)
                else:
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, str) and node.startswith(("http://", "https://")):
            fallback.append(node)

    walk(obj)
    seen = set()
    out = []
    for u in preferred + fallback:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _download(url: str, dest: Path) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": "OpenLegend-Art-Workflow/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return len(data)


def cmd_higgs_image(args: argparse.Namespace) -> int:
    out_img = external_output(args.out)
    out_img.parent.mkdir(parents=True, exist_ok=True)
    prompt = Path(args.prompt_file).read_text(encoding="utf-8").strip()

    bal_before = _run(["higgsfield", "account", "status"]).stdout.strip()
    cmd = [
        "higgsfield", "generate", "create", args.model,
        "--prompt", prompt,
        "--resolution", args.resolution,
        "--aspect_ratio", args.aspect_ratio,
        "--wait", "--json",
    ]
    if args.thinking_level and args.model == "nano_banana_2_1":
        cmd.extend(["--thinking_level", args.thinking_level])
    if args.quality:
        cmd.extend(["--quality", args.quality])
    if args.background:
        cmd.extend(["--background", args.background])
    if args.seed is not None:
        cmd.extend(["--seed", str(args.seed)])
    for ref in args.image or []:
        cmd.extend(["--image", str(Path(ref).resolve())])

    res = _run(cmd, timeout=600)
    if res.returncode != 0:
        sys.stderr.write(f"higgsfield failed ({res.returncode}):\n{res.stderr}\n{res.stdout}\n")
        return res.returncode

    job_json_path = out_img.with_suffix(".job.json")
    job_json_path.write_text(res.stdout, encoding="utf-8")
    payload = json.loads(res.stdout)
    urls = _extract_urls(payload)
    img_urls = [u for u in urls if not any(u.split("?", 1)[0].lower().endswith(ext) for ext in (".mp4", ".webm", ".glb"))]
    if not img_urls:
        sys.stderr.write(f"No image URL found in Higgsfield output: {res.stdout[:800]}\n")
        return 2
    nbytes = _download(img_urls[0], out_img)
    bal_after = _run(["higgsfield", "account", "status"]).stdout.strip()
    print(json.dumps({
        "ok": True,
        "model": args.model,
        "out": str(out_img),
        "bytes": nbytes,
        "jobJson": str(job_json_path),
        "url": img_urls[0],
        "balanceBefore": bal_before,
        "balanceAfter": bal_after,
    }, indent=2))
    return 0


def cmd_meshy_multiview(args: argparse.Namespace) -> int:
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bal_before = _run(["meshy", "api", "GET", "/balance"]).stdout.strip()
    images_csv = ",".join(str(Path(p).resolve()) for p in args.images)
    cmd = [
        "meshy", "multi-image-to-3d", "create",
        "--image-urls", images_csv,
        "--geometry-resolution", args.geometry_resolution,
        "--should-texture", "true" if args.texture else "false",
        "--texture-model", args.texture_model,
        "--enable-pbr", "true" if args.pbr else "false",
        "--texture-resolution", args.texture_resolution,
        "--remove-lighting", "true" if args.remove_lighting else "false",
        "--target-formats", "glb,fbx",
        "-o", str(out_dir),
        "--all-assets",
        "--save-json", str(out_dir / "meshy-task.json"),
        "--timeout", "900",
    ]
    if args.operation_id:
        cmd.extend(["--operation-id", args.operation_id])
    if args.texture_prompt:
        cmd.extend(["--texture-prompt", args.texture_prompt])
    if args.ai_model:
        cmd.extend(["--data", json.dumps({"ai_model": args.ai_model})])

    res = _run(cmd, timeout=1200)
    bal_after = _run(["meshy", "api", "GET", "/balance"]).stdout.strip()
    (out_dir / "cli-stdout.json").write_text(res.stdout, encoding="utf-8")
    if res.returncode != 0:
        sys.stderr.write(f"meshy failed ({res.returncode}):\n{res.stderr}\n{res.stdout}\n")
        return res.returncode

    print(json.dumps({
        "ok": True,
        "outDir": str(out_dir),
        "balanceBefore": _safe_meshy_balance(bal_before),
        "balanceAfter": _safe_meshy_balance(bal_after),
        "files": sorted(p.name for p in out_dir.iterdir()),
    }, indent=2))
    return 0


def cmd_meshy_remesh(args: argparse.Namespace) -> int:
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bal_before = _run(["meshy", "api", "GET", "/balance"]).stdout.strip()
    cmd = [
        "meshy", "remesh", "create",
        "--topology", args.topology,
        "--target-polycount", str(args.target_polycount),
        "--target-formats", "glb,fbx",
        "-o", str(out_dir),
        "--all-assets",
        "--save-json", str(out_dir / "meshy-remesh.json"),
        "--timeout", "600",
    ]
    if args.input_task_id:
        cmd.extend(["--input-task-id", args.input_task_id])
    elif args.model_path:
        cmd.extend(["--model-url", str(Path(args.model_path).resolve())])
    else:
        raise ValueError("Provide --input-task-id or --model-path")

    res = _run(cmd, timeout=900)
    bal_after = _run(["meshy", "api", "GET", "/balance"]).stdout.strip()
    (out_dir / "cli-stdout.json").write_text(res.stdout, encoding="utf-8")
    if res.returncode != 0:
        sys.stderr.write(f"meshy remesh failed ({res.returncode}):\n{res.stderr}\n{res.stdout}\n")
        return res.returncode
    print(json.dumps({
        "ok": True,
        "outDir": str(out_dir),
        "balanceBefore": _safe_meshy_balance(bal_before),
        "balanceAfter": _safe_meshy_balance(bal_after),
        "files": sorted(p.name for p in out_dir.iterdir()),
    }, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Shell-safe provider runner for garment authoring")
    sub = p.add_subparsers(dest="cmd", required=True)

    hi = sub.add_parser("higgs-image")
    hi.add_argument("--model", default="nano_banana_2_1")
    hi.add_argument("--prompt-file", required=True)
    hi.add_argument("--out", required=True)
    hi.add_argument("--resolution", default="2k")
    hi.add_argument("--aspect-ratio", default="1:1")
    hi.add_argument("--thinking-level", default="high")
    hi.add_argument("--quality", default="")
    hi.add_argument("--background", default="")
    hi.add_argument("--seed", type=int, default=None)
    hi.add_argument("--image", action="append", default=[])

    mm = sub.add_parser("meshy-multiview")
    mm.add_argument("--images", nargs="+", required=True)
    mm.add_argument("--out-dir", required=True)
    mm.add_argument("--geometry-resolution", default="2k", choices=["standard", "2k"])
    mm.add_argument("--texture", action="store_true", default=True)
    mm.add_argument("--no-texture", dest="texture", action="store_false")
    mm.add_argument("--texture-model", default="meshy-7", choices=["meshy-7", "meshy-n1"])
    mm.add_argument("--pbr", action="store_true", default=True)
    mm.add_argument("--no-pbr", dest="pbr", action="store_false")
    mm.add_argument("--texture-resolution", default="4k", choices=["2k", "4k", "8k"])
    mm.add_argument("--remove-lighting", action="store_true", default=True)
    mm.add_argument("--no-remove-lighting", dest="remove_lighting", action="store_false")
    mm.add_argument("--texture-prompt", default="")
    mm.add_argument("--ai-model", default="")
    mm.add_argument("--operation-id", default="")

    mr = sub.add_parser("meshy-remesh")
    mr.add_argument("--input-task-id", default="")
    mr.add_argument("--model-path", default="")
    mr.add_argument("--out-dir", required=True)
    mr.add_argument("--topology", default="quad", choices=["quad", "triangle"])
    mr.add_argument("--target-polycount", type=int, default=12000)

    return p


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv[1:])
    if args.cmd == "higgs-image":
        return cmd_higgs_image(args)
    if args.cmd == "meshy-multiview":
        return cmd_meshy_multiview(args)
    if args.cmd == "meshy-remesh":
        return cmd_meshy_remesh(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
