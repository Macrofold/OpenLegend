#!/usr/bin/env python3
"""Cook the committed Open Legend entry project on a native build host.

The output is an unsigned internal build candidate. Release access, asset
promotion, and platform signing are separate operations.
"""

import argparse
from functools import cache
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import plistlib
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import urlsplit

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
MAP = "/Engine/Maps/Entry"
DESCRIPTOR = "OpenLegend.uproject"
ENGINE_VERSION = (5, 9, 0)
ENGINE_VERSION_TEXT = ".".join(map(str, ENGINE_VERSION))
PLUGINS = (
    "EnhancedInput/EnhancedInput.uplugin",
    "Runtime/ProceduralMeshComponent/ProceduralMeshComponent.uplugin",
    "Animation/RigLogic/RigLogic.uplugin",
    "ChaosCloth/ChaosCloth.uplugin",
    "ChaosClothAsset/ChaosClothAsset.uplugin",
    "Mutable/Mutable.uplugin",
    "Experimental/MutableClothing/MutableClothing.uplugin",
    "Runtime/HairStrands/HairStrands.uplugin",
    "Experimental/HairStrandsMutable/HairStrandsMutable.uplugin",
    "Animation/IKRig/IKRig.uplugin",
    "Animation/ControlRig/ControlRig.uplugin",
)
ART_PLUGINS = (
    "Experimental/PythonScriptPlugin/PythonScriptPlugin.uplugin",
    "Interchange/Runtime/Interchange.uplugin",
    "Interchange/Editor/InterchangeEditor.uplugin",
    "Interchange/Assets/InterchangeAssets.uplugin",
    "Interchange/Extensions/OpenUSD/InterchangeOpenUSD.uplugin",
)
STUDIO_EDITOR_PLUGINS = (
    "MetaHuman/MetaHumanCharacter/MetaHumanCharacter.uplugin",
    "MetaHuman/MetaHumanAnimator/MetaHuman.uplugin",
    "MetaHuman/MetaHumanSDK/MetaHumanSDK.uplugin",
    "Animation/DNACalib/DNACalib.uplugin",
    "ChaosClothAssetDataflowNodes/ChaosClothAssetDataflowNodes.uplugin",
    "ChaosClothAssetUsdDataflowNodes/ChaosClothAssetUsdDataflowNodes.uplugin",
    "ChaosOutfitAsset/ChaosOutfitAsset.uplugin",
    "Experimental/MutableDataflow/MutableDataflow.uplugin",
    "MovieScene/MovieRenderPipeline/MovieRenderPipeline.uplugin",
)
ART_RECIPE = "tools/current-art.json"
ART_IMPORT = "tools/import_current_art.py"
WORLD_SHADERS = ("tools/OutdoorSurface.ush", "tools/RiverSurface.ush",
                 "tools/HearthSurface.ush", "tools/FireVolume.ush", "tools/DustPuff.ush")
SCENERY_IMPORT = "tools/prepare_scenery.py"
WORLD_ART_RENDER = "tools/render_world_art.cjs"
GLASS_RENDER = "tools/render_glass.cjs"
MERCENARY_IMPORT = "tools/prepare_mercenary.cjs"
COMBAT_ART = "tools/prepare_combat_art.py"
STAGE_RUNTIME_CHARACTERS = "tools/stage_runtime_characters.py"
COMBAT_ATTACHMENTS = (("guard", "guardAttachment"), ("strike", "strikeAttachment"))
SOURCE_ROOTS = (DESCRIPTOR, "Config", "Source", "LICENSE", ART_RECIPE, ART_IMPORT, SCENERY_IMPORT,
                "tools/prepare_relief.py",
                "tools/crown.py", "tools/field_grass.py", "tools/hearth.py", "tools/workshop.py", "tools/grizzly.py",
                "tools/felled.py", "tools/goods_pictures.py", "tools/made_goods.py", "tools/work_sounds.py", *WORLD_SHADERS,
                WORLD_ART_RENDER, GLASS_RENDER, MERCENARY_IMPORT, COMBAT_ART, STAGE_RUNTIME_CHARACTERS)


def capture(*command, env):
    # Callers parse stdout as a commit, version, architecture or JSON. Keep warnings separate.
    return subprocess.check_output(command, text=True, env=env).strip()


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def files(root):
    entries = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            if not path.resolve(strict=True).is_relative_to(root):
                raise ValueError(f"The build contains an external link: {relative}")
            entries.append({"path": relative, "link": os.readlink(path)})
        elif path.is_file():
            entries.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest(path)})
        elif not path.is_dir():
            raise ValueError(f"Unexpected build output: {relative}")
    return entries


def write_receipt(output, receipt):
    temporary = output / ".receipt.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "receipt.json")


def checkout_project(work, revision, env):
    source = capture("git", "-C", REPO, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}", env=env)
    archive = work / "source.tar"
    with archive.open("wb") as output:
        subprocess.run(
            # Keep the staged source hashes independent of the host's checkout settings.
            ["git", "-C", REPO, "-c", "core.autocrlf=false", "archive", f"{source}:apps/unreal", *SOURCE_ROOTS],
            stdout=output, env=env, check=True,
        )
    project = work / "project"
    with tarfile.open(archive) as tree:
        for entry in tree:
            path = PurePosixPath(entry.name)
            if path.is_absolute() or ".." in path.parts or "\\" in entry.name or ":" in entry.name:
                raise ValueError("The input archive contains an invalid project path.")
            destination = project.joinpath(*path.parts)
            if entry.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            elif entry.isfile():
                destination.parent.mkdir(parents=True, exist_ok=True)
                with tree.extractfile(entry) as data, destination.open("xb") as output:
                    shutil.copyfileobj(data, output)
            else:
                raise ValueError(f"The project contains an unsupported link or file: {path}")
    archive.unlink()
    association = json.loads((project / DESCRIPTOR).read_bytes()).get("EngineAssociation")
    if association != ENGINE_VERSION_TEXT.rsplit(".", 1)[0]:
        raise ValueError(
            f"Commit {source} selects Unreal Engine {association!r}. "
            f"Use its own packaging recipe or select a revision for Unreal Engine {ENGINE_VERSION_TEXT}."
        )
    return source, project


def native_target():
    machine = platform.machine().lower()
    if sys.platform == "darwin" and machine == "arm64":
        return "Mac", "arm64", "RunUAT.sh", "UnrealEditor-Cmd"
    if sys.platform == "win32" and machine in {"amd64", "x86_64"}:
        return "Win64", "x64", "RunUAT.bat", "UnrealEditor.exe"
    raise ValueError("Use native Python on an Apple Silicon Mac or x64 Windows build host.")


def tool_environment():
    # Pass environment variables the native tools need. Provider credentials,
    # application sessions, and signing credentials stay in the caller.
    allowed = {
        "PATH", "PATHEXT", "HOME", "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL", "USER",
        "USERNAME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA",
        "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "SYSTEMDRIVE",
        "SYSTEMROOT", "WINDIR", "COMSPEC", "NUMBER_OF_PROCESSORS",
        "DEVELOPER_DIR", "VISUALSTUDIOVERSION", "VCTOOLSVERSION", "WINDOWSSDKVERSION", "INCLUDE",
        "LIB", "LIBPATH", "ONECORESDKDIR", "WINDOWSSDKDIR", "OPEN_LEGEND_ASSET_WORKSPACE",
        # Unreal replaces the hyphen in UE-ZenDataPath with an underscore on Apple platforms.
        "UE_ZENDATAPATH", "UE-ZENDATAPATH",
        "UNREALBUILDTOOL_BUILDCONFIGURATION__MAXPARALLELACTIONS",
    }
    return {key: value for key, value in os.environ.items() if key.upper() in allowed}


def toolchain(target, env):
    if target == "Mac":
        # The 5.8.4 installed Mac accelerator can crash in directory interception.
        return {
            "xcode": capture("xcodebuild", "-version", env=env),
            "sdk": capture("xcrun", "--sdk", "macosx", "--show-sdk-version", env=env),
            "compiler": capture("xcrun", "--sdk", "macosx", "clang", "--version", env=env),
        }, ["-ubtargs=-NoUBA"]

    versions = {key.upper(): value for key, value in env.items()}
    compiler = versions.get("VCTOOLSVERSION", "")
    sdk = versions.get("WINDOWSSDKVERSION", "").rstrip("\\/")
    version = versions.get("VISUALSTUDIOVERSION", "").split(".", 1)[0]
    family = {"17": "VisualStudio2022", "18": "VisualStudio2026"}.get(version)
    if family is None:
        raise ValueError("Use the x64 Developer Command Prompt from Visual Studio 2022 or 2026.")
    if not all(re.fullmatch(r"\d+(?:\.\d+){2,3}", value) for value in (compiler, sdk)):
        raise ValueError("Open an x64 Visual Studio Developer Command Prompt with the selected Windows SDK.")
    return {
        "compiler": compiler,
        "sdk": sdk,
        "visualStudio": family,
    }, [f"-ubtargs=-Compiler={family} -CompilerVersion={compiler} -WindowsSdkVersion={sdk}"]


def deployment_config(project, origin, world, development):
    url = urlsplit(origin)
    # Match the client session's authority characters and length before cooking.
    if (
        url.scheme not in {"http", "https"}
        or len(url.netloc) > 255
        or not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]+)?", url.netloc)
        or url.port == 0
        or origin != f"{url.scheme}://{url.netloc}"
        or (
            url.scheme == "http"
            and (not development or url.hostname != "127.0.0.1" or url.port is None)
        )
    ):
        raise ValueError("Use HTTPS, or pass --development for an explicit http://127.0.0.1 loopback origin.")
    if not world or any(not char.isprintable() for char in world) or any(char in world for char in '[]";'):
        raise ValueError("Supply the configured world identifier.")
    config = project / "Config" / "DefaultGame.ini"
    lines = config.read_text(encoding="utf-8").splitlines()
    # Change the existing deployment section in the isolated project only.
    if lines.count("[OpenLegend.Connection]") != 1:
        raise ValueError("The project must declare one OpenLegend.Connection section.")
    section = lines.index("[OpenLegend.Connection]") + 1
    end = next((index for index in range(section, len(lines)) if lines[index].startswith("[")), len(lines))
    for key, value in (("Origin", origin), ("World", world)):
        (index,) = tuple(
            number for number in range(section, end) if lines[number].startswith(f"{key}=")
        )
        # Unreal treats unquoted // as a comment when importing values.
        lines[index] = f"{key}={json.dumps(value, ensure_ascii=False)}"
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_command(tool, arguments, env):
    command = [str(tool), *arguments]
    if sys.platform == "win32" and Path(tool).suffix.lower() in {".bat", ".cmd"}:
        # cmd.exe expands %VAR% even inside a quoted argument.
        if any(any(char in value for char in '\r\n"%!^&|<>') for value in command):
            raise ValueError("Use ordinary paths for the engine and Windows build output.")
        shell = str(Path(env["SYSTEMROOT"]) / "System32" / "cmd.exe")
        quoted = " ".join(f'"{part}"' for part in command)
        command = f'"{shell}" /d /v:off /s /c "{quoted}"'
    return command


def run_uat(uat, arguments, env, log):
    with log.open("wb") as output:
        return subprocess.run(
            build_command(uat, arguments, env), env=env, stdout=output,
            stderr=subprocess.STDOUT, check=False,
        ).returncode


def neutral_model_height(read_source, source, released):
    """Read the grounded model's authored height in metres, matched to its exact motion export."""
    prefix = PurePosixPath(source).parent
    if source.startswith("apps/client/src/props/art-study/"):
        catalog = json.loads(read_source(str(prefix / "catalog.json")))
        matches = [asset["bounds"] for asset in catalog["assets"]
                   if asset.get("animatedFile") == PurePosixPath(source).name
                   and asset.get("animatedSha256") == released["sha256"]]
        heights = [box["max"][1] - box["min"][1] for box in matches]
    else:
        preparation = json.loads(read_source(str(prefix / "preparation.json")))
        heights = [entry["heightMetres"] for entry in preparation if entry["runtimeSha256"] == released["sha256"]]
    if len(heights) != 1 or not math.isfinite(heights[0]) or heights[0] <= 0:
        raise ValueError(f"Missing neutral height for the selected animated model {source}.")
    return heights[0]


def selected_static_contacts(read_source, files):
    """Resolve the player’s selected appearances against this exact public release."""
    root = "apps/client/src/props/art-study/"
    selections = json.loads(read_source(root + "selections.json"))
    catalogs = sorted({str(PurePosixPath(path).parent / "catalog.json") for path in files
                       if path.startswith(root) and path.endswith(".glb")})
    available = {}
    for catalog in catalogs:
        content = json.loads(read_source(catalog))
        for asset in content["assets"]:
            source = str(PurePosixPath(catalog).parent / asset["file"])
            if source in files:
                available["study:" + asset["id"]] = (catalog, asset, source)
    contacts, notices = {}, set()
    for appearance, selected in selections.items():
        found = available.get(selected) or available.get(appearance)
        if not found:
            continue
        catalog, asset, source = found
        if asset.get("animatedFile"):
            continue
        sources = [source]
        if asset.get("depletedFile"):
            depleted = str(PurePosixPath(catalog).parent / asset["depletedFile"])
            if depleted in files:
                sources.append(depleted)
        # The view may identify the original appearance or the selected export directly.
        contacts[appearance] = contacts["study:" + asset["id"]] = sources
        notices.add(catalog)
    return contacts, notices


def prepare_current_art(work, project, editor, revision, env, log, combat_fit_plan=None,
                        outdoor_source=None, woodland_source=None, wildlife_source=None, relief_source=None):
    try:
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        import brotli  # FontTools needs Brotli to unpack the released WOFF2 fonts.
    except ImportError as error:
        raise ValueError("Preparing the released menu fonts requires fonttools[woff].") from error

    @cache
    def read_source(path):
        """Read exact Git bytes once per path for this build's models, contacts and notices."""
        return subprocess.check_output(["git", "-C", REPO, "cat-file", "blob", f"{revision}:{path}"], env=env)

    recipe = json.loads((project / ART_RECIPE).read_text(encoding="utf-8"))
    index = json.loads(read_source("assets/locks/development.json"))
    inputs = {}
    def add_input(source, media_type):
        entry = index["files"][source]
        if (entry["boundary"], entry["accessDomain"], entry["mediaType"]) != (
            "runtime", "public", media_type,
        ):
            raise ValueError(f"Expected public runtime {media_type} for {source}.")
        inputs[source] = entry

    for source in recipe["models"].values():
        add_input(source, "model/gltf-binary")
    model_yaw = recipe["modelYawDegrees"]
    wildlife = recipe["developmentWildlife"]
    cycles = recipe["gaits"]
    if cycles.keys() - {*recipe["models"].values(), wildlife["file"]}:
        raise ValueError("Gaits must name selected motion sources.")
    for gaits in cycles.values():
        if not gaits or gaits[0]["minSpeed"] != 0 or any(
            not math.isfinite(value) or value <= 0 for gait in gaits
            for value in (gait["strideMetres"], gait["fastestCycleSeconds"])
        ) or any(a["minSpeed"] >= b["minSpeed"] for a, b in zip(gaits, gaits[1:])):
            raise ValueError("Gaits need increasing speed thresholds from zero, positive stride and cycle time.")
    if set(model_yaw) - set(recipe["models"].values()) or any(
        type(yaw) not in (int, float) or not math.isfinite(yaw) for yaw in model_yaw.values()
    ):
        raise ValueError("Model yaw must name a selected model source and give its finite angle.")
    mercenary = recipe["mercenary"]
    for source in mercenary.values():
        add_input(source, {".glb": "model/gltf-binary", ".json": "application/json",
                           ".png": "image/png"}[PurePosixPath(source).suffix])
    contacts, contact_notices = selected_static_contacts(read_source, index["files"])
    for alias, appearance in recipe["staticAliases"].items():
        contacts[alias] = contacts[appearance]
    contact_sources = sorted({path for paths in contacts.values() for path in paths})
    for source in contact_sources:
        add_input(source, "model/gltf-binary")
    item_directory = PurePosixPath(recipe["itemArtDirectory"])
    item_art = [source for source in index["files"] if PurePosixPath(source).parent == item_directory
                and source.endswith(".png")]
    reader_art = item_art + recipe["portraits"]
    for source in reader_art:
        add_input(source, "image/png")
    for source in recipe["illustrations"].values():
        add_input(source, "image/png")
    map_source = recipe["map"]
    add_input(map_source, "image/jpeg")
    skin = "apps/client/src/design-system/gildmoss"
    kit_source = recipe["menuKit"]
    add_input(kit_source, "application/json")
    crest = {state: str(PurePosixPath(kit_source).parent / f"crest/button-{state}@2x.png")
             for state in ("normal", "hover", "pressed", "unavailable")}
    crest_ornament = str(PurePosixPath(kit_source).parent / "crest/button-label-ornament@2x.png")
    filigree = str(PurePosixPath(kit_source).parent / "filigree/frame@1x.png")
    add_input(filigree, "image/png")
    for source in (*crest.values(), crest_ornament):
        add_input(source, "image/png")
    menu_icons = {
        f"{tone}/{icon}.svg": f"{skin}/icons/svg/{tone}/{icon}.svg"
        for icon in recipe["menuIcons"] for tone in ("silver", "gold")
    }
    menu_icons.update({source.removeprefix(f"{skin}/icons/"): source for source in index["files"]
                       if source.startswith(f"{skin}/icons/hud/") and source.endswith(".svg")})
    for source in menu_icons.values():
        add_input(source, "image/svg+xml")
    menu_fonts = {family: f"{skin}/fonts/{family}/{family}-latin-wght-normal.woff2"
                  for family in ("gelasio", "figtree")}
    menu_fonts["gelasio-italic"] = f"{skin}/fonts/gelasio/gelasio-latin-wght-italic.woff2"
    for source in menu_fonts.values():
        add_input(source, "font/woff2")
    for family in ("gelasio", "figtree"):
        add_input(f"{skin}/fonts/{family}/OFL.txt", "text/plain")
    menu_seal = recipe["menuSeal"]
    add_input(menu_seal, "image/png")
    add_input(recipe["scenery"], "application/json")
    outdoors = json.loads(read_source(recipe["outdoors"]))
    relief = outdoors["relief"]
    heightmap = project / "Content/Relief/Heights.bin"
    surveys = runpy.run_path(str(project / "tools/prepare_relief.py"))
    surveys["prepare"](relief_source, heightmap, relief)
    if digest(heightmap) != relief["sha256"]:
        raise ValueError("The prepared horizon does not match the survey selection.")
    for source in outdoors["scenery"].values():
        add_input(source, "model/gltf-binary")
    panel_root = "apps/client/src/design-system/art/character-panels"
    add_input(f"{panel_root}/styles.json", "application/json")
    for source in index["files"]:
        if source.startswith(panel_root + "/") and source.endswith(("/layout.json", "/plate@2x.png")):
            add_input(source, "application/json" if source.endswith(".json") else "image/png")
    selected = work / "selected-art.json"
    selected.write_text(json.dumps({"release": index["release"], "files": inputs}), encoding="utf-8")
    workspace = work / "art-source"
    pnpm = shutil.which("pnpm", path=env.get("PATH"))
    if not pnpm:
        raise ValueError("Install the repository's developer dependencies to prepare the current public art.")
    # This recipe selects development.json. Its public blobs live under /development.
    public_config = json.loads(read_source("assets/config.json"))
    public_config["runtimeEnvironment"] = "development"
    delivery = work / "public-development.json"
    delivery.write_text(json.dumps(public_config), encoding="utf-8")
    args = ["exec", "tsx", "scripts/assets.ts", "workspace", "--public", "--config", str(delivery), "--index",
            str(selected), "--all", "--output", str(workspace)]
    with log.open("wb") as output:
        subprocess.run(
            build_command(pnpm, args, env),
            cwd=REPO, env=env, stdout=output, stderr=subprocess.STDOUT, check=True,
        )

    # This independently pinned development release only supplies cook inputs.
    # The game server and existing worlds keep their own presentation release.
    surfaces = json.loads(read_source("assets/locks/outdoor-materials.json"))
    texture_set = {name for group in ("textures", "bark", "atlases") for name in outdoors[group].values()}
    if texture_set != set(surfaces["files"]) or any(
        (f["mediaType"], f["boundary"], f["accessDomain"]) !=
        ({".jpg": "image/jpeg", ".png": "image/png"}.get(PurePosixPath(path).suffix), "runtime", "public")
        for path, f in surfaces["files"].items()
    ):
        raise ValueError("The selected outdoor texture set must match the public runtime material release.")
    scans = work / "surface-source"
    if outdoor_source:
        # Development may inspect the artist's CC0 maps before
        # publication. Stage isolated copies and admit only the pinned bytes.
        for name, record in surfaces["files"].items():
            if not name.startswith("apps/unreal/Content/Outdoor/") or PurePosixPath(name).name != name.split("/", 4)[-1]:
                raise ValueError(f"Unexpected outdoor material path: {name}")
            staged = scans / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(outdoor_source / name, staged)
            if staged.stat().st_size != record["bytes"] or digest(staged) != record["sha256"]:
                raise ValueError(f"The outdoor source does not match the selected revision: {name}")
    else:
        surface_index = work / "surface-index.json"
        surface_index.write_text(json.dumps(surfaces), encoding="utf-8")
        with log.open("ab") as output:
            subprocess.run(
                build_command(pnpm, ["exec", "tsx", "scripts/assets.ts", "workspace", "--public", "--config",
                                     str(delivery), "--index", str(surface_index), "--all", "--output", str(scans)], env),
                cwd=REPO, env=env, stdout=output, stderr=subprocess.STDOUT, check=True,
            )

    # Bake the selected opening's ground and practice target alongside the released art.
    opening = read_source("packages/domain/src/worlds/base/config/first-playable/opening.yaml").decode("utf-8")
    ground_seed = re.search(r"^seed: (\d+)\s*$", opening, re.MULTILINE).group(1)
    drawings = work / "art.ts"
    drawings.write_bytes(read_source("apps/client/src/art.ts"))
    surface_scans = {name: str(scans / source) for name, source in outdoors["textures"].items()}
    slopes = [surface_scans[name] for name in ("SwardNormal", "LoamNormal", "CliffNormal")]
    with log.open("ab") as output:
        subprocess.run(["node", str(project / WORLD_ART_RENDER), str(drawings), str(work), ground_seed, *slopes],
                       cwd=REPO, env=env, stdout=output, stderr=subprocess.STDOUT, check=True, timeout=60)
    illustrations = {key: str(workspace / source) for key, source in recipe["illustrations"].items()}
    illustrations["practice-target:practice-target"] = str(work / "practice-target.png")
    models = {key: str(workspace / source) for key, source in recipe["models"].items()}
    for module in ("mercenary-cloth", "cloth-solver"):
        source = f"apps/client/src/characters/{module}.ts"
        (work / f"{module}.ts").write_bytes(read_source(source))
    # Clips that people work with. The world's `work` data says which part of each one it plays.
    work_clips = {movement["clip"] for movement in outdoors["work"]["movements"].values()}
    parts = work / "mercenary-source.json"
    parts.write_text(json.dumps({"body": models["mercenary-model"], "clips": ["Idle", "Run", *sorted(work_clips)], **{
        key: str(workspace / source) for key, source in mercenary.items()
    }}), encoding="utf-8")
    assembled = work / "Peacock.glb"
    result = subprocess.run(["node", str(project / MERCENARY_IMPORT), str(parts), str(assembled)],
                            cwd=REPO, text=True, stdout=subprocess.PIPE, env=env, check=True)
    mercenary_height = float(result.stdout)
    models["mercenary-model"] = str(assembled)
    heights = {key: mercenary_height if key == "mercenary-model" else neutral_model_height(
        read_source, source, inputs[source]) for key, source in recipe["models"].items()}
    # Keep local evaluation assets separate from the public runtime release.
    model_sources = recipe["models"].copy()
    extras = {}
    if wildlife_source:
        key, source = wildlife["appearance"], wildlife["file"]
        prepared_bear = work / source
        rig = runpy.run_path(str(project / "tools/grizzly.py"))
        if rig["SOURCE_SHA256"] != wildlife["sha256"]:
            raise ValueError("The selected bear must match the strike rig.")
        rig["prepare"](wildlife_source / source, prepared_bear)
        model_sources[key], models[key] = source, str(prepared_bear)
        heights[key], model_yaw[source] = wildlife["heightMetres"], wildlife["yawDegrees"]
        extras[key] = ["Strike"]
    for key, source in model_sources.items():
        for gait in cycles.get(source, []):
            if gait["clip"] != "Run":
                extras.setdefault(key, []).append(gait["clip"])
    for key in recipe["workers"]:
        extras.setdefault(key, []).extend(sorted(work_clips))
    combat_fits = {}
    prepared_combat_models = {}
    if combat_fit_plan:
        specifications = json.loads(combat_fit_plan.read_text(encoding="utf-8"))
        if not specifications or specifications.keys() - recipe["models"].keys():
            raise ValueError("Combat fit plans must reference selected imported appearances.")
        for number, (appearance, specification) in enumerate(specifications.items()):
            profile = specification["bodyProfile"]
            if not isinstance(profile, str) or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", profile):
                raise ValueError(f"Invalid body profile in combat fit for {appearance}.")
            for role, field in COMBAT_ATTACHMENTS:
                if attachment := specification.get(field):
                    source, *_ = contacts[attachment["appearance"]]
                    if inputs[source]["sha256"] != attachment["sha256"]:
                        raise ValueError(f"Refit the {role} for the selected attachment on {appearance}.")
            combat_fits[appearance] = {
                **specification,
                "referenceHeight": heights[appearance],
                "modelYawDegrees": model_yaw.get(recipe["models"][appearance], 0),
                "export": str(work / f"combat-fit-{number}.json"),
            }
            if specification.get("gestures"):
                posed = work / f"CombatModel{number}.glb"
                subprocess.run([sys.executable, str(project / COMBAT_ART), models[appearance], str(posed),
                                str(combat_fit_plan), appearance, str(heights[appearance])],
                               env=env, check=True)
                models[appearance] = str(posed)
                prepared_combat_models[appearance] = digest(posed)

    # A module-free editor project imports content before the game module is
    # compiled. Both projects use the same logical /Game/CurrentArt root.
    importer = work / "importer"
    importer.mkdir()
    # glTF imports and mesh section edits occur serially in the commandlet;
    # async mesh compilation may otherwise wait on an editor tick that never runs.
    (importer / "Config").mkdir()
    (importer / "Config" / "DefaultEngine.ini").write_text(
        "[ConsoleVariables]\nEditor.AsyncStaticMeshCompilation=0\nEditor.AsyncTextureCompilation=0\n",
        encoding="utf-8")
    import_project = importer / "CurrentArt.uproject"
    import_project.write_text(json.dumps({
        "FileVersion": 3,
        "Plugins": [{"Name": name, "Enabled": True} for name in (
            "PythonScriptPlugin", "Interchange", "InterchangeEditor",
        )],
    }), encoding="utf-8")
    driver = importer / Path(ART_IMPORT).name
    shutil.copyfile(project / ART_IMPORT, driver)
    forms = {}
    woodland = {}
    if woodland_source:
        woodland = outdoors["woodland"]
        forms = woodland["forms"]
        if set(forms) != set(outdoors["canopy"]) or not all(
            family["canopyMetres"] > 0 and family["understory"] and family["canopy"]
            for family in forms.values()
        ):
            raise ValueError("Every canopy family needs short and tall forms and a height in metres.")
        trees = work / "woodland"
        shutil.copytree(woodland_source, trees, symlinks=True)
        inventory = json.dumps(files(trees), sort_keys=True).encode()
        if hashlib.sha256(inventory).hexdigest() != woodland["sha256"]:
            raise ValueError("The woodland source does not match the selected revision.")
    extra = work / "outdoor-sources.json"
    extra.write_text(json.dumps({
        "models": {key: str(workspace / source) for key, source in outdoors["scenery"].items() if key not in forms},
        "queryOnly": list(forms),
        "atlases": {key: str(scans / name) for key, name in outdoors["atlases"].items()},
    }), encoding="utf-8")
    prepared = json.loads(capture(sys.executable, project / SCENERY_IMPORT,
                                  workspace / recipe["scenery"], work / "scenery", extra, env=env))
    scenery = prepared["scenery"]
    field = woodland.get("field", {})
    for group in ("Sward", "Brush", "Stone", "Floor"):
        if woodland and len(field.get(group, [])) != 6:
            raise ValueError(f"Missing mesh roles for {group} in the woodland recipe.")
    if woodland:
        # The two returns use Rock Face 02 and 01, long exposures use Coastal Cliff 02.
        faces = [trees / field["Stone"][i] for i in (1, 2, 0)]
        joints = work / "RockJoints.png"
        surveys["prepare_cliff"](faces, heightmap.with_name("Cliff.bin"), joints)
        surface_scans["RockJoints"] = str(joints)
    tree_models = [family[layer] for family in forms.values() for layer in ("understory", "canopy")]
    woodland_models = sorted({slug for group in (*tree_models, *field.values()) for slug in group})
    for slug in woodland_models:
        shape, = (trees / slug).glob("*.gltf")
        scenery["woodland-" + slug] = str(shape)
    for shader in WORLD_SHADERS:
        shutil.copyfile(project / shader, importer / Path(shader).name)
    panels = json.loads((workspace / panel_root / "styles.json").read_bytes())
    tokens = json.loads(read_source(f"{skin}/tokens.json"))
    panels["colors"] = {"meter." + t["name"]: t["value"] for t in tokens["color"]["tokens"]
                       if t["name"] in ("health", "food", "energy")}
    frame_request = {}
    for entry in panels["styles"]:
        style = entry["id"]
        layout = json.loads((workspace / panel_root / entry["layout"]).read_bytes())
        if layout["id"] != style or style in frame_request or not re.fullmatch(r"[a-z0-9-]+", style):
            raise ValueError(f"Invalid character frame {style}")
        frame_request[style] = str(workspace / panel_root / style / "plate@2x.png")
        # Preserve the release's own coordinates; no per-style UI code or copies of the artwork.
        positions = layout["layout"]
        entry.update(portrait=positions["portrait"], lockButton=positions["lockButton"], needs=positions["glass"]["needs"],
                     statuses=positions["glass"]["statuses"], statusLayout=positions["statuses"], rows=positions["needs"]["rows"])
    request = importer / "art-request.json"
    request.write_text(json.dumps({
        "contacts": {source: str(workspace / source) for source in contact_sources},
        "modeled": prepared["modeled"], "draft": prepared["draft"], "sounds": prepared["sounds"],
        "scenery": scenery,
        "conventionalModels": ["woodland-" + slug for slug in woodland_models],
        "treeModels": ["woodland-" + slug for slug in sorted(set().union(*tree_models))],
        "substrate": str(work / "substrate.png"),
        "barkScans": {name: str(scans / source) for name, source in outdoors["bark"].items()},
        "surfaceScans": {**surface_scans, "GroundBlend": str(work / "ground-blend.png")},
        "groundPaint": {kind: str(work / f"painted-{kind}.png") for kind in ("grass", "earth")},
        "models": models,
        "extraClips": extras,
        "combatFits": combat_fits,
        "readerArt": {source: str(workspace / source) for source in reader_art} | prepared["goods"],
        "illustrations": illustrations,
        "map": str(workspace / map_source),
        "menuSeal": str(workspace / menu_seal),
        "characterFrames": frame_request,
    }), encoding="utf-8")
    with log.open("ab") as output:
        # Shader compile results require a renderer even in the unattended importer.
        subprocess.run(
            [str(editor), str(import_project), "-run=pythonscript",
             # Unreal interprets backslash escapes in quoted Windows script paths.
             f"-Script={driver.as_posix()}",
             "-unattended", "-AllowCommandletRendering", "-nosplash", "-nop4", "-nosound", "-stdout",
             "-FullStdOutLogOutput"],
            env=env, stdout=output, stderr=subprocess.STDOUT, check=True,
        )
    imported = json.loads(request.with_name("art-bindings.json").read_text(encoding="utf-8"))
    bindings, map_texture = imported["models"], imported["map"]
    seal_texture = imported["menuSeal"]
    if not re.fullmatch(r"/Game/CurrentArt/Interface/[\w.-]+", seal_texture):
        raise ValueError("The Unreal importer did not return the released game menu seal.")
    if not re.fullmatch(r"/Game/CurrentArt/Map/[\w.-]+", map_texture):
        raise ValueError("The Unreal importer did not return the released map texture.")
    if bindings.keys() != model_sources.keys() or not all(
        paths and all(re.fullmatch(r"/Game/CurrentArt/Model[0-9]+/[\w./·-]+", path)
                      for path in [*paths, *imported["clips"][key].values()])
        for key, paths in bindings.items()
    ):
        raise ValueError("The Unreal importer did not return one binding per released model.")
    pictures = imported["illustrations"]
    if pictures.keys() != illustrations.keys() or not all(
        re.fullmatch(r"/Game/CurrentArt/Illustration[0-9]+/[\w.-]+", path)
        for path in pictures.values()
    ):
        raise ValueError("The Unreal importer did not return each released illustration.")
    for key, height in heights.items():
        bindings[key].insert(0, str(height))
    bindings.update({key: [path] for key, path in pictures.items()})
    bindings["practice-target:practice-target"] = ["picture", "1.6", "1", pictures["practice-target:practice-target"]]
    contact_meshes = imported["contacts"]
    if contact_meshes.keys() != set(contact_sources) | prepared["modeled"].keys() or not all(
        re.fullmatch(r"/Game/CurrentArt/Contact[0-9]+/[\w./·-]+", path)
        for path in contact_meshes.values()
    ):
        raise ValueError("Expected one cooked static mesh for every selected contact model.")
    for key in prepared["modeled"]:
        if key in prepared["grounds"]:
            continue
        # A pile looks the same whether it came from broken rock or from somebody's bag.
        for look in ("resource:" + key[5:], "item:" + key[5:]) if key.startswith("pile:") else (key,):
            # A trunk keeps its own origin, at the stump. Everything else is centred on its place.
            bindings[look] = ["staticFire" if key.endswith("#lit") else "laid" if key.startswith("felled-trunk")
                              else "static", contact_meshes[key]]
    for appearance, sources in contacts.items():
        if appearance in bindings:
            raise ValueError(f"Conflicting static and animated or illustrated art for {appearance}.")
        bindings[appearance] = ["static", contact_meshes[sources[0]]]
        if len(sources) > 1:
            bindings[appearance + "#depleted"] = ["static", contact_meshes[sources[1]]]
    shutil.copytree(importer / "Content" / "CurrentArt", project / "Content" / "CurrentArt")
    # Native Slate reads the same standalone SVGs as the browser. Its FreeType
    # build requires unpacking the webfont container before loading a typeface.
    interface = project / "Content/Slate/Gildmoss"
    for name, source in menu_icons.items():
        target = interface / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(workspace / source, target)
    kit = json.loads((workspace / kit_source).read_text(encoding="utf-8"))
    glass_recipe = work / "jade-glass-material.ts"
    glass_recipe.write_bytes(read_source("apps/client/src/design-system/jade-glass-material.ts"))
    hud_tokens = work / "hud-gradients.json"
    tokens = json.loads(read_source("apps/client/src/design-system/tokens/tokens.json"))
    theme = tokens["themes"]["gildmoss"]
    glass_tokens = {key: theme["variables"][key] for key in (
        "metal-gold-rim", "daylight-dial-face", "daylight-dial-sky", "shadow-panel", "shadow-tooltip",
    )}
    glass_tokens.update({key: theme["night"][key] for key in ("primary-glow", "selected-glow")})
    glass_tokens.update({token["name"]: token["value"]["gildmoss"] for token in tokens["color"]["tokens"]
                         if token["name"] in ("canvas", "highlight-quiet")})
    hud_tokens.write_text(json.dumps(glass_tokens), encoding="utf-8")
    def kit_image(part, density, source):
        image = part["files"][density]
        if (image["path"].removeprefix("exports/") != source
                or any(image[field] != inputs[source][field] for field in ("sha256", "bytes"))):
            raise ValueError(f"The selected interface release differs from its kit at {source}.")
        return image

    frame = kit["parts"]["filigree.frame"]
    kit_image(frame, "1x", filigree)
    shutil.copyfile(workspace / filigree, interface / "filigree.png")
    crest_bindings = []
    crest_design_height = kit["parts"]["crest.button-normal"]["designSize"][1]
    for state, source in crest.items():
        part = kit["parts"][f"crest.button-{state}"]
        released = kit_image(part, "2x", source)
        width, height = part["size"]
        top, right, bottom, left = part["slice"]
        margins = (left / width, top / height, right / width, bottom / height)
        top, right, bottom, left = part["outset"]
        # Keep the selected two-density artwork intact. Slate paints each slice
        # at the actual control's scale, including the space outside its hit box.
        shutil.copyfile(workspace / source, interface / f"crest-{state}.png")
        crest_bindings.append("|".join(map(str, (
            state, released["width"], released["height"], *margins, left, top, right, bottom,
        ))))
    ornament = kit["parts"]["crest.button-label-ornament"]
    kit_image(ornament, "2x", crest_ornament)
    shutil.copyfile(workspace / crest_ornament, interface / "crest-ornament.png")
    with log.open("ab") as output:
        subprocess.run(["node", str(project / GLASS_RENDER), str(glass_recipe), str(interface), str(hud_tokens)],
                       cwd=REPO, env=env, stdout=output, stderr=subprocess.STDOUT, check=True, timeout=120)
    font_faces = {
        "gelasio": ("gelasio", 600), "gelasio-italic": ("gelasio-italic", 400),
        "figtree": ("figtree", 500), "figtree-semibold": ("figtree", 600),
        "figtree-bold": ("figtree", 700),
    }
    for face, (family, weight) in font_faces.items():
        # Preserve the release timestamp so identical faces have stable receipt hashes.
        with TTFont(workspace / menu_fonts[family], recalcTimestamp=False) as font:
            font.flavor = None
            instantiateVariableFont(font, {"wght": weight}).save(interface / f"{face}.ttf")
    for family in ("gelasio", "figtree"):
        shutil.copyfile(workspace / f"{skin}/fonts/{family}/OFL.txt", interface / f"{family}-OFL.txt")
    for entry in panels["styles"]:
        entry["texture"] = imported["characterFrames"][entry["id"]]
        if not entry["texture"].startswith("/Game/CurrentArt/CharacterFrame"):
            raise ValueError("Missing cooked character frame")
    (interface / "CharacterFrames.json").write_text(json.dumps(panels), encoding="utf-8")
    work_sounds = imported["workSounds"]
    if {name: len(takes) for name, takes in work_sounds.items()} != {
            name: len(takes) for name, takes in prepared["sounds"].items()} or not all(
            re.fullmatch(r"/Game/CurrentArt/WorkSounds/[\w.]+", path) for takes in work_sounds.values() for path in takes):
        raise ValueError("The Unreal importer did not return every work sound.")
    # How work looks and sounds is the world's data. The client reads it as it stands.
    labour = outdoors["work"]
    if missing := {entry["sound"] for entry in (*labour["kinds"].values(), *labour["falling"].values())} - work_sounds.keys():
        raise ValueError(f"No such work sound: {sorted(missing)}")
    (interface / "Work.json").write_text(json.dumps({**labour, "sounds": work_sounds}), encoding="utf-8")
    release = index["release"]
    config = project / "Config" / "DefaultGame.ini"
    contents = config.read_text(encoding="utf-8")
    cook = '[/Script/UnrealEd.ProjectPackagingSettings]\n'
    contents = contents.replace(cook, cook + '+DirectoriesToAlwaysCook=(Path="/Game/CurrentArt")\n', 1)
    contents = contents.replace(cook, cook + '+DirectoriesToAlwaysStageAsUFS=(Path="Slate/Gildmoss")\n', 1)
    fields = {
        "OwnerKind": release["owner"]["kind"], "OwnerId": release["owner"]["id"],
        "AssetId": release["assetId"], "RevisionId": release["revisionId"],
        "ManifestSha256": release["manifestSha256"],
        "MapFile": map_source, "MapTexture": map_texture,
        "TerrainMaterial": imported["terrainMaterial"],
        "RiverMaterial": imported["riverMaterial"],
        "FireVolume": imported["fireVolume"], "DustPuff": imported["dustPuff"],
        **outdoors["margin"],
        "PictureMask": imported["pictureMask"], "SceneReveal": imported["sceneReveal"],
        "MenuSeal": seal_texture,
    }
    settings = [contents.rstrip(), "", "[OpenLegend.Art]"]
    settings.extend(f"{key}={json.dumps(value)}" for key, value in fields.items())
    reader_textures = imported["readerArt"]
    if reader_textures.keys() != set(reader_art) | prepared["goods"].keys() or not all(
        re.fullmatch(r"/Game/CurrentArt/ReaderArt/[\w.-]+", path) for path in reader_textures.values()
    ):
        raise ValueError("Missing cooked reader artwork from the selected public release.")
    for kind, source in recipe["illustrations"].items():
        if not source.startswith(panel_root) and source not in reader_art:
            settings.append(f"+ReaderArt={json.dumps(source + '|' + pictures[kind])}")
    settings.extend(f"+ReaderArt={json.dumps(key + '|' + path)}" for key, path in reader_textures.items())
    settings.append("MenuFiligree=" + "|".join(map(str, [*frame["size"], *frame["slice"], *frame["outset"]])))
    settings.append("MenuCrestGeometry=" + "|".join(map(str, [crest_design_height, *ornament["size"]])))
    settings.extend(f"+MenuCrest={entry}" for entry in crest_bindings)
    settings.extend(f"+MenuIcon={icon}" for icon in recipe["menuIcons"])
    settings.append(f"LandscapeHorizon={outdoors['horizon']}")
    settings.extend(f"+Embed={json.dumps(key)}" for key in outdoors["embed"])
    settings.extend(f"+Canopy={json.dumps(key)}" for key in outdoors["canopy"])
    for key, family in forms.items():
        layers = [",".join("woodland-" + slug for slug in family[layer]) for layer in ("understory", "canopy")]
        settings.append("+TreeForm=" + json.dumps("|".join([key, str(family["canopyMetres"]), *layers])))
    for group, slugs in field.items():
        settings.extend(f"+{group}Form={json.dumps('woodland-' + slug)}" for slug in slugs)
    settings.extend(f"+SurfaceFinish={json.dumps(key + '|' + finish)}"
                    for key, finish in outdoors["finishes"].items())
    structure_colors = json.loads(read_source(recipe["structureColors"]))
    settings.extend(
        f"+Structure={json.dumps(role + ':' + material + '|' + color)}"
        for role, materials in structure_colors.items() for material, color in materials.items()
    )
    settings.extend(
        f"+Model={json.dumps('|'.join((key, *paths)), ensure_ascii=False)}"
        for key, paths in bindings.items()
    )
    settings.extend(
        f"+ModelYaw={json.dumps(f'{key}|{model_yaw[source]}')}"
        for key, source in model_sources.items() if source in model_yaw
    )
    for key, source in model_sources.items():
        clips = imported["clips"][key]
        for gait in cycles.get(source, []):
            binding = (f"{key}|{clips[gait['clip']]}|{gait['minSpeed']}|"
                       f"{gait['strideMetres']}|{gait['fastestCycleSeconds']}")
            settings.append(f"+Gait={json.dumps(binding)}")
        if "Strike" in clips:
            settings.append("+Strike=" + json.dumps(key + "|" + clips["Strike"]))
        if key in recipe["workers"]:
            settings.extend("+WorkClip=" + json.dumps("|".join((key, name, clips[name]))) for name in sorted(work_clips))
    fit_receipts = {}
    if combat_fits:
        published_fits = log.parent / "combat-fits"
        published_fits.mkdir()
        for appearance, specification in combat_fits.items():
            if "|" in appearance:
                raise ValueError("A fitted appearance cannot contain the config separator.")
            source = Path(specification["export"])
            sha256 = digest(source)
            file = published_fits / f"{sha256}.json"
            shutil.copyfile(source, file)
            fit_receipts[appearance] = {"bodyProfile": specification["bodyProfile"], "sha256": sha256,
                                       "path": file.relative_to(log.parent).as_posix()}
            if appearance in prepared_combat_models:
                fit_receipts[appearance]["preparedMeshSha256"] = prepared_combat_models[appearance]
            settings.append(f"+CombatFit={json.dumps(f'{appearance}|{sha256}')}")
            attached = [(role, field, specification[field]) for role, field in COMBAT_ATTACHMENTS if field in specification]
            mounts = (json.loads(source.with_suffix(".mounts.json").read_text(encoding="utf-8"))
                      if attached else {})
            for role, field, attachment in attached:
                mount = mounts[role]
                values = mount["transform"]
                item = attachment["itemId"] if role == "strike" else ""
                if (len(values) != 8 or any(not math.isfinite(number) for number in values)
                        or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", mount["bone"])
                        or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", mount["appearance"])
                        or mount["appearance"] != attachment["appearance"]
                        or (role == "strike" and not re.fullmatch(r"[a-zA-Z0-9_.:-]+", item))):
                    raise ValueError(f"Invalid fitted {role} transform for {appearance}.")
                settings.append("+CombatMount=" + json.dumps("|".join((appearance, role, item,
                    mount["appearance"], mount["bone"], *map(str, values)))))
                fit_receipts[appearance][field] = item if role == "strike" else True
            clips = json.loads(source.with_suffix(".clips.json").read_text(encoding="utf-8"))
            for key, clip in clips.items():
                if not re.fullmatch(r"[a-zA-Z0-9_.:-]+", key) or not re.fullmatch(
                        r"/Game/CurrentArt/Model[0-9]+/[\w./·-]+", clip["path"]):
                    raise ValueError(f"Invalid cooked combat clip for {appearance}.")
                binding = "|".join((appearance, key, "1" if clip["looping"] else "0", clip["path"]))
                settings.append(f"+CombatClip={json.dumps(binding, ensure_ascii=False)}")
    if imported["scenery"].keys() != scenery.keys():
        raise ValueError("Unreal did not import all released scenery shapes.")
    for key, path in imported["scenery"].items():
        if not re.fullmatch(r"/Game/CurrentArt/Scenery[0-9]+/[\w./-]+", path):
            raise ValueError("Expected a cooked static scenery mesh.")
        settings.append(f"+Scenery={json.dumps(key + '|' + path)}")
    settings.extend(f"+Scenery={json.dumps(key + '|' + contact_meshes[key])}" for key in prepared["grounds"])
    config.write_text("\n".join(settings) + "\n", encoding="utf-8")
    notices = work / "notices"
    notices.mkdir()
    if wildlife_source:
        (notices / "Wildlife.txt").write_text(wildlife["credit"] + "\n", encoding="utf-8")
    (notices / "Outdoor.txt").write_text(
        f"Terrain adapted from {relief['source']}\n{relief['credit']}\n{relief['license']}\n\n"
        "Poly Haven, CC0 1.0 (https://polyhaven.com/license)\n"
        + "".join(f"https://polyhaven.com/a/{asset}\n" for asset in (
            "forrest_ground_01", "mossy_rock", "jolcham_oak_bark_01", "leafy_grass",
            "tree_small_02", "grass_medium_01", "fern_02", "boulder_01", "shrub_04", "fir_tree_01",
        )),
        encoding="utf-8",
    )
    if woodland:
        (notices / "Woodland.txt").write_text(
            "".join(f"{asset}\n{url}\n" for asset, url in woodland["credits"].items()), encoding="utf-8")
    for name in sorted(set(recipe["notices"]) | contact_notices):
        path = Path(name)
        out = notices / path.parent.name / path.name
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(read_source(name))
    return {
        "staticContacts": {source: inputs[source] for source in contact_sources},
        **({"developmentWildlife": {**wildlife, "preparedSha256": digest(prepared_bear)}} if wildlife_source else {}),
        "scenery": {"path": recipe["scenery"], **inputs[recipe["scenery"]]},
        "surfaceScans": surfaces,
        "surfaceSource": "local" if outdoor_source else "development",
        "relief": relief,
        "woodland": woodland,
        "outdoors": {key: {"path": source, **inputs[source]} for key, source in outdoors["scenery"].items()},
        "release": release, "models": {source: inputs[source] for source in
                                       [*recipe["models"].values(), *mercenary.values()]},
        "illustrations": {source: inputs[source] for source in recipe["illustrations"].values()},
        "map": {"path": map_source, **inputs[map_source]},
        "menuSeal": {"path": menu_seal, **inputs[menu_seal]},
        **({"combatFits": fit_receipts, "combatFitPlanSha256": digest(combat_fit_plan)} if fit_receipts else {}),
        "characterPanels": {source: entry for source, entry in inputs.items() if source.startswith(panel_root + "/")},
        "menuArtwork": {source: inputs[source] for source in
                       [kit_source, filigree, *crest.values(), crest_ornament, *menu_icons.values(), *menu_fonts.values(),
                        *(f"{skin}/fonts/{family}/OFL.txt" for family in ("gelasio", "figtree"))]},
    }, notices


def prepare_mutable_characters(work, project, editor, env, log, studio_content):
    """Stage and sanitize UE 5.9 Mutable character & modular wardrobe assets into /Game/."""
    recipe = json.loads((project / ART_RECIPE).read_text(encoding="utf-8"))
    cfg = recipe.get("mutableCharacters")
    if not cfg:
        return None
    art_tools = REPO / "apps" / "unreal" / "Plugins" / "OpenLegendArtTools"
    if not art_tools.is_dir():
        raise ValueError(f"Missing OpenLegendArtTools plugin required for offline Mutable staging: {art_tools}")
    sys.path.insert(0, str(project / "tools"))
    import stage_runtime_characters

    stage_receipt = stage_runtime_characters.stage_and_sanitize(
        engine_editor_cmd=editor,
        studio_content=studio_content,
        target_content=project / "Content",
        art_tools_plugin=art_tools,
        work_dir=work,
        log_path=log,
        env=env,
    )

    config = project / "Config" / "DefaultGame.ini"
    contents = config.read_text(encoding="utf-8")
    cook = "[/Script/UnrealEd.ProjectPackagingSettings]\n"
    for folder in ("/Game/Characters", "/Game/Wardrobe"):
        entry = f'+DirectoriesToAlwaysCook=(Path="{folder}")\n'
        if entry not in contents:
            contents = contents.replace(cook, cook + entry, 1)

    lines = [contents.rstrip()]
    if "[OpenLegend.Art]" not in contents:
        lines.extend(["", "[OpenLegend.Art]"])

    scalar_map = (
        ("MutableCharacterObject", "characterObject"),
        ("MutableFallbackObject", "fallbackObject"),
        ("MutableBodyDriverMesh", "bodyDriverMesh"),
        ("MutableHeadDriverMesh", "headDriverMesh"),
        ("MutableIdleAnim", "idleAnim"),
        ("MutableWalkAnim", "walkAnim"),
        ("MutableRunAnim", "runAnim"),
        ("MutableHeadIdleAnim", "headIdleAnim"),
        ("MutableHeadWalkAnim", "headWalkAnim"),
        ("MutableHeadRunAnim", "headRunAnim"),
        ("MutableHeadSyncAnimBP", "headSyncAnimBP"),
        ("MutablePlateRbanAnimBP", "plateRbanAnimBP"),
        ("MutablePlateRbanPhysics", "plateRbanPhysics"),
        ("MutableBodyPhysics", "bodyPhysics"),
        ("MutableClothCollisionPhysics", "clothCollisionPhysics"),
        ("MutableWetStatusId", "wetStatusId"),
    )
    for ini_key, json_key in scalar_map:
        val = cfg.get(json_key)
        if val:
            lines.append(f"{ini_key}={json.dumps(val)}")
    if "referenceHeightCm" in cfg:
        lines.append(f"MutableReferenceHeightCm={cfg['referenceHeightCm']}")
    if "modelYaw" in cfg:
        lines.append(f"MutableModelYaw={cfg['modelYaw']}")

    groom_map = (
        ("MutableGroomEyebrows", "eyebrows"),
        ("MutableGroomEyelashes", "eyelashes"),
        ("MutableGroomHair", "hair"),
        ("MutableGroomHairHatFlat", "hairHatFlat"),
    )
    grooms = cfg.get("grooms", {})
    for ini_key, gkey in groom_map:
        parts = grooms.get(gkey)
        if parts:
            lines.append(f"{ini_key}={json.dumps('|'.join(parts))}")

    for slot_opt, asset_path in cfg.get("chaosCloth", {}).items():
        lines.append(f"+MutableChaosCloth={json.dumps(f'{slot_opt}|{asset_path}')}")
    for dye_name, rgba in cfg.get("dyes", {}).items():
        csv = ",".join(f"{float(c):.4f}" for c in rgba)
        lines.append(f"+MutableDye={json.dumps(f'{dye_name}|{csv}')}")
    for appearance, prof in cfg.get("profiles", {}).items():
        wardrobe_csv = ",".join(f"{slot}:{opt}" for slot, opt in prof.get("wardrobe", {}).items())
        fields = [
            appearance,
            f"{float(prof.get('muscleMass', 0.5)):.4f}",
            f"{float(prof.get('fullness', 0.0)):.4f}",
            f"{float(prof.get('statureMetres', 1.78)):.4f}",
            "1" if prof.get("showHair", True) else "0",
            str(prof.get("dye", "")),
            f"{float(prof.get('wear', 0.0)):.4f}",
            wardrobe_csv,
        ]
        lines.append(f"+MutableProfile={json.dumps('|'.join(fields))}")
    for def_id, pair in cfg.get("equipment", {}).items():
        if len(pair) == 2:
            lines.append(f"+MutableEquipment={json.dumps(f'{def_id}|{pair[0]}|{pair[1]}')}")

    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return stage_receipt


def enable_mac_backing_scale(project, engine):
    # The modern Xcode build consumes this project template before signing.
    # Preserve the pinned engine's product fields while enabling Retina backing.
    relative = "Build/Mac/Resources/Info.Template.plist"
    template = engine / relative
    destination = project / relative
    with (destination if destination.is_file() else template).open("rb") as source:
        metadata = plistlib.load(source)
    metadata["NSHighResolutionCapable"] = True
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        plistlib.dump(metadata, output, sort_keys=False)


def game_executable(package, target, config, env):
    # Unreal decorates non-Development build products with platform and
    # configuration, including the Mac app bundle copied into the archive.
    name = "OpenLegend" if config == "Development" else f"OpenLegend-{target}-{config}"
    product = f"{name}.app" if target == "Mac" else f"Binaries/Win64/{name}.exe"
    matches = list(package.rglob(product))
    if len(matches) != 1:
        raise ValueError(f"Expected one archived game at {product}, found {len(matches)}.")
    artifact = matches[0]
    if target == "Mac":
        with (artifact / "Contents" / "Info.plist").open("rb") as data:
            metadata = plistlib.load(data)
        if metadata.get("NSHighResolutionCapable") is not True:
            raise ValueError("The packaged app must opt in to native Retina backing pixels.")
        binary = metadata["CFBundleExecutable"]
        if Path(binary).name != binary:
            raise ValueError("Invalid packaged executable name.")
        game = artifact / "Contents" / "MacOS" / binary
        if capture("xcrun", "lipo", "-archs", game, env=env) != "arm64":
            raise ValueError("The packaged app must contain native arm64 code.")
        return game

    game = artifact
    with game.open("rb") as data:
        header = data.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise ValueError("Invalid Windows game executable.")
        data.seek(int.from_bytes(header[60:64], "little"))
        if data.read(6) != b"PE\x00\x00\x64\x86":
            raise ValueError("The packaged executable must contain native x64 code.")
    return game


def build(options):
    target, arch, launcher, editor_path = native_target()
    config = "Development" if options.development else "Shipping"
    if (options.outdoor_source or options.woodland_source or options.wildlife_source or options.relief_source) and (
        not options.development or options.without_art
    ):
        raise ValueError("Local art inputs need a full-art Development build.")
    if options.without_art and options.combat_fit_plan:
        raise ValueError("Combat fit export requires the selected artwork.")
    if options.without_art and options.ue5_character_studio:
        raise ValueError("Mutable character staging requires the selected artwork.")
    engine = options.engine.expanduser().resolve(strict=True) / "Engine"
    version_file = engine / "Build" / "Build.version"
    version = json.loads(version_file.read_text(encoding="utf-8-sig"))
    if tuple(version[key] for key in ("MajorVersion", "MinorVersion", "PatchVersion")) != ENGINE_VERSION:
        raise ValueError(f"Use the pinned Unreal Engine {ENGINE_VERSION_TEXT} build.")
    platform_directory = engine / "Binaries" / target
    uat = engine / "Build" / "BatchFiles" / launcher
    uat_assembly = engine / "Binaries" / "DotNET" / "AutomationTool" / "AutomationTool.dll"
    required_binaries = [uat, uat_assembly, platform_directory / editor_path]
    if options.ue5_character_studio is not None and target == "Win64":
        required_binaries.append(platform_directory / "UnrealEditor-Cmd.exe")
    for path in required_binaries:
        if not path.is_file():
            raise ValueError(f"Install or build the native Unreal editor and AutomationTool first. Missing {path}")

    if options.output.expanduser().is_symlink():
        raise ValueError("Choose a new build output directory instead of a link.")
    output = options.output.expanduser().resolve()
    if output.is_relative_to(engine.parent) or any((ancestor / ".git").exists() for ancestor in (output, *output.parents)):
        raise ValueError("Choose a build output outside Unreal Engine and all Git checkouts.")
    receipt = {
        "outcome": "failed",
        "configuration": config,
        "target": target,
        "architecture": arch,
        "map": MAP,
        "engineVersion": version,
        "engineBuildSha256": digest(version_file),
        "automationToolSha256": digest(uat_assembly),
        "editorSha256": digest(platform_directory / editor_path),
        "recipeSha256": digest(Path(__file__)),
        "plugins": {
            plugin: digest(engine / "Plugins" / plugin)
            for plugin in (
                *PLUGINS,
                *(() if options.without_art else (
                    *ART_PLUGINS,
                    *(p for p in STUDIO_EDITOR_PLUGINS if options.ue5_character_studio and (engine / "Plugins" / p).is_file()),
                )),
            )
        },
    }
    output.mkdir(mode=0o700)
    try:
        env = tool_environment()
        receipt["toolchain"], sdk_arguments = toolchain(target, env)
        with tempfile.TemporaryDirectory(prefix=".work-", dir=output) as temporary:
            work = Path(temporary)
            receipt["sourceCommit"], project = checkout_project(work, options.revision, env)
            deployment_config(project, options.origin, options.world, options.development)
            if target == "Mac":
                enable_mac_backing_scale(project, engine)
            notices = None
            if not options.without_art:
                receipt["art"], notices = prepare_current_art(
                    work, project, platform_directory / editor_path, receipt["sourceCommit"],
                    env, output / "art-import.log", options.combat_fit_plan, options.outdoor_source,
                    options.woodland_source, options.wildlife_source, options.relief_source,
                )
                if options.ue5_character_studio is not None:
                    editor_cmd = platform_directory / ("UnrealEditor-Cmd.exe" if target == "Win64" else editor_path)
                    receipt["mutableCharacters"] = prepare_mutable_characters(
                        work, project, editor_cmd, env,
                        output / "mutable-stage.log", options.ue5_character_studio.expanduser().resolve(strict=True),
                    )
            receipt["projectFiles"] = files(project)
            package = work / "archive"
            status = run_uat(
                uat,
                [
                    "BuildCookRun", "-nocompileuat", "-unattended", "-nop4", "-utf8output", "-nosign",
                    f"-project={project / DESCRIPTOR}", "-target=OpenLegend",
                    f"-targetplatform={target}", f"-clientarchitecture={arch}",
                    f"-clientconfig={config}", f"-map={MAP}", "-build", "-cook", "-stage",
                    "-pak", "-iostore", "-nodebuginfo", "-package", "-archive", f"-archivedirectory={package}",
                    *sdk_arguments,
                ],
                env, output / "build.log",
            )
            receipt["exitCode"] = status
            if status:
                raise ValueError(f"BuildCookRun exited with {status}. See the external build.log.")
            receipt["executable"] = game_executable(package, target, config, env).relative_to(package).as_posix()
            shutil.copyfile(project / "LICENSE", package / "OpenLegend-LICENSE.txt")
            if notices is not None:
                shutil.copytree(notices, package / "OpenLegend-Art-Notices")
            receipt["outputFiles"] = files(package)
            package.rename(output / "package")
        receipt["outcome"] = "built"
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as error:
        receipt["failure"] = str(error)
        raise
    except KeyboardInterrupt:
        receipt["failure"] = "Build interrupted."
        raise
    finally:
        write_receipt(output, receipt)

    print(f"Build candidate and receipt saved to {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True, type=Path, help=f"Native Unreal Engine {ENGINE_VERSION_TEXT} directory")
    parser.add_argument("--output", required=True, type=Path, help="New directory outside every Git checkout")
    parser.add_argument("--origin", required=True, help="Trusted Rust server origin")
    parser.add_argument("--world", required=True, help="Expected world served by that origin")
    parser.add_argument("--without-art", action="store_true", help="Build with geometry placeholders for local debugging.")
    parser.add_argument("--outdoor-source", type=Path, help="Development workspace with the exact locked CC0 maps.")
    parser.add_argument("--relief-source", type=Path, help="Directory of the pinned Environment Agency survey ZIPs.")
    parser.add_argument("--woodland-source", type=Path, help="Development workspace with the exact prepared tree and ground set.")
    parser.add_argument("--wildlife-source", type=Path, help="Development directory containing the pinned grizzly.glb.")
    parser.add_argument("--combat-fit-plan", type=Path, help="Authored fit plan for selected imported appearances.")
    parser.add_argument("--ue5-character-studio", type=Path,
                        help=f"Optional external UE {ENGINE_VERSION_TEXT} studio Content directory to stage & sanitize /Game/Characters and /Game/Wardrobe.")
    parser.add_argument("--development", action="store_true", help="Cook a Development build that can reach explicit local play")
    parser.add_argument("--revision", default="HEAD", help="Commit containing the Unreal project")
    try:
        build(parser.parse_args())
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Build interrupted.\n")


if __name__ == "__main__":
    main()
