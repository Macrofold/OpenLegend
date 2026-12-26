"""Stage the committed client with its generated art into a project that stays, so later edits rebuild only what changed.

Calls the functions of ../package.py in its own order. That recipe deletes its project after every build, which makes
each small shader edit cost a full import. Run through setup.sh, which sets the environment.
"""
import json, os, sys, time
from pathlib import Path

repo, work = Path(os.environ["REPO"]), Path(os.environ["WORK"])
sys.path.insert(0, str(repo / "apps/unreal/tools"))
import package

engine, stage, start = Path(os.environ["ENGINE_ROOT"]) / "Engine", work / "stage", time.time()
version = json.loads((engine / "Build/Build.version").read_text(encoding="utf-8-sig"))
if tuple(version[k] for k in ("MajorVersion", "MinorVersion", "PatchVersion")) != package.ENGINE_VERSION:
    sys.exit(f"Use Unreal Engine {package.ENGINE_VERSION_TEXT}.")
stage.mkdir()
env = package.tool_environment()
env["UE_CmdLineArgs"] = os.environ["UE_CmdLineArgs"]
source, project = package.checkout_project(stage, "HEAD", env)
package.deployment_config(project, "http://127.0.0.1:3242", "ue-preview", True)
package.enable_mac_backing_scale(project, engine)
# IMPORT_EDITOR and RELIEF let a rehearsal reuse a finished import. Leave them unset otherwise.
editor = Path(os.environ.get("IMPORT_EDITOR", engine / "Binaries/Mac/UnrealEditor-Cmd"))
relief = Path(os.environ["RELIEF"]) if "RELIEF" in os.environ else None
art, _ = package.prepare_current_art(stage, project, editor, source, env, work / "logs/art-import.log", relief_source=relief)
(stage / "receipt.json").write_text(json.dumps({"sourceCommit": source, "art": art, "seconds": round(time.time() - start)}, indent=1))
