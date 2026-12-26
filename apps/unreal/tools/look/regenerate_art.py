"""Rebuild chosen generated materials with the current importer script and .ush files, over the finished import.
Usage: build.sh art all | terrain trunk canopy weather plants reveal fire ...
  terrain = ground and river, trunk = bark, canopy = leaves, plants = gatherable grasses, fire = hearth and flames,
  weather = rain, bolts, scorch marks, the wet and snowy coat on everything else, mist.
Uses the importer's own materials-only mode: materials are emptied and refilled in place, so their instances stay
attached and imported textures are reused. A new builder needs an entry in GROUPS."""
import os, shutil, subprocess, sys
from pathlib import Path
GROUPS = {
    "canopy": (["Presentation/Canopy"], "foliage_material()"),
    "trunk": (["Presentation/Trunk"], 'bark_material(plan["barkScans"])'),
    "fire": (["Hearth/HearthSurface", "Hearth/FireVolume"], 'make_fire_materials(plan["draft"])'),
    # Gatherable plants and masked-leaf static contacts (grass scans, berry bushes, shrubs, ferns, saplings).
    "plants": (["Presentation/ScanCutout", "Presentation/ContactLeaf"],
               'cutout = scan_cutout_material(); leaf = contact_leaf_material(); '
               '[cut_out_grass_scan(unreal.load_asset(f"/Game/CurrentArt/{p}"), cutout) for p in PLANTS]; '
               '[weather_contact_leaves(unreal.load_asset(f"/Game/CurrentArt/{c}"), leaf) for c in CONTACTS]'),
    "reveal": (["Presentation/PictureSilhouette", "Presentation/SceneryReveal"], "make_reveal_materials()"),
    "terrain": (["Presentation/TerrainTiles", "Presentation/RiverSurface"],
                'make_terrain_material(plan["groundPaint"], plan["substrate"], plan["surfaceScans"])'),
    "weather": (["Presentation/Falling", "Presentation/Bolt", "Presentation/Scorch", "Presentation/WeatherCoat",
                 "Presentation/WeatherMist"], 'make_weather_materials(plan["substrate"])'),
}
work, engine = Path(os.environ["WORK"]), Path(os.environ["ENGINE_ROOT"])
tools = Path(os.environ["REPO"]) / "apps/unreal/tools"
importer, content = work / "stage/importer", work / "stage/project/Content/CurrentArt"
names = list(GROUPS) if sys.argv[1:] == ["all"] else sys.argv[1:]
if not names or set(names) - set(GROUPS): sys.exit(__doc__)
source = (tools / "import_current_art.py").read_text(encoding="utf-8")
last = 'run(Path(__file__).with_name("art-request.json"))'
if source.count(last) != 1 or "\nmaterials_only = False" not in source:
    sys.exit("This importer has no materials-only mode or its final line changed; update regenerate_art.py.")
scans = sorted((importer / "Content/CurrentArt").glob("Contact*/*/Materials/grass_medium_01.uasset")) if "plants" in names else []
plants = [f"{m.parents[1].relative_to(importer / 'Content/CurrentArt').as_posix()}/StaticMeshes/{m.parents[1].name}" for m in scans]
contact_meshes = sorted((importer / "Content/CurrentArt").glob("Contact*/*/StaticMeshes/*.uasset")) if "plants" in names else []
contacts = [f"{m.relative_to(importer / 'Content/CurrentArt').with_suffix('').as_posix()}" for m in contact_meshes]
script = importer / "regenerate.py"
script.write_text(source.replace(last, 'materials_only = True\n'
    'plan = json.loads(Path(__file__).with_name("art-request.json").read_text(encoding="utf-8"))\n'
    # One editor start costs minutes, so try every group and report all their errors together.
    f'import traceback\nfailed = []\nPLANTS = {plants}\nCONTACTS = {contacts}\n'
    + "\n".join(f"try: {GROUPS[n][1]}\nexcept Exception: failed.append({n!r}); print('GROUP FAILED', {n!r}, traceback.format_exc())"
                for n in GROUPS if n in names)
    + '\nif failed: raise RuntimeError(f"Failed groups: {failed}")\nprint("REGENERATED")\n'), encoding="utf-8")
for shader in tools.glob("*.ush"): shutil.copy2(shader, importer / shader.name)
contact_dirs = sorted({m.parents[2] for m in contact_meshes})
folders = [importer / "Content/CurrentArt" / f for f in ("Presentation", "Hearth")] + contact_dirs
spare = importer / "Saved/previous"
for folder in folders: shutil.copytree(folder, spare / folder.name, dirs_exist_ok=True)
made = [f"{a}.uasset" for n in names for a in GROUPS[n][0]] + [f"{p}.uasset" for p in plants]
before = {n: (importer / "Content/CurrentArt" / n).stat().st_mtime_ns for n in made if (importer / "Content/CurrentArt" / n).exists()}
log = work / "logs/regenerate.log"
editor = engine / ("Engine/Binaries/Win64/UnrealEditor-Cmd.exe" if sys.platform == "win32" else "Engine/Binaries/Mac/UnrealEditor-Cmd")
extra = ["-RenderOffscreen"] if sys.platform == "win32" else []
with log.open("wb") as out:
    code = subprocess.run([str(editor), str(importer / "CurrentArt.uproject"),
        # Unreal interprets backslash escapes in quoted Windows -Script paths; forward slashes work everywhere.
        "-run=pythonscript", f"-Script={script.as_posix()}", "-unattended", "-AllowCommandletRendering", *extra, "-nosplash", "-nop4", "-nosound",
        "-stdout", "-FullStdOutLogOutput"], stdout=out, stderr=subprocess.STDOUT, timeout=5400).returncode
stale = [n for n in made if not (importer / "Content/CurrentArt" / n).exists()
         or (importer / "Content/CurrentArt" / n).stat().st_mtime_ns == before.get(n)]
if code or stale or b"REGENERATED" not in log.read_bytes():
    for folder in folders: shutil.copytree(spare / folder.name, folder, dirs_exist_ok=True)
    text = log.read_text(errors="replace").splitlines()
    print("\n".join(l[:400] for l in text if "GROUP FAILED" in l or "RuntimeError" in l or "rror:" in l)[:6000])
    sys.exit(f"Editor exit {code}, not rebuilt {stale}. Earlier assets restored (new files may remain); see {log}")
# The shared weather values and the two redrawn pictures are saved in Presentation as well, so copy whole folders.
for folder in folders: shutil.copytree(folder, content / folder.name, dirs_exist_ok=True)
print("regenerated", *made)
