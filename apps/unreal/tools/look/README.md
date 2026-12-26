# Change how the world looks, and see it

Build the game once on your Mac or Windows computer, then change a shader or the C++ and photograph the result in minutes, always in the background. Made for the [weather look](../../../../docs/projects/weather-tech-design.md#how-to-change-and-check-the-look), and useful for any change to ground, bark, plants, water or sky. A release build still goes through [package.py](../../README.md#build-the-first-slice).

Both Apple silicon Macs (Metal) and Windows x64 computers (Direct3D 12 SM5, with the Rust game server in Ubuntu under WSL2) are supported.

## Set up once (macOS)

1. Install what the [client](../../README.md) and the [repository](../../../../README.md) need: Unreal Engine 5.9.0, Xcode, Node with pnpm, Rust, Python 3.11 or newer, and PostgreSQL on this Mac.
2. Developer does two things that an agent cannot: sign in with `aws login --profile openlegend --region us-east-2`, and [allow this computer's address](../../../../docs/asset-workflow.md#add-a-person-or-a-computer) at the shared art records. Both are needed for the art records and for private pictures in S3.
3. Choose a work folder outside every checkout, on a disk with 60 GB free, and run:

```sh
export WORK=$HOME/OpenLegend-look        # Set it in every new terminal.
apps/unreal/tools/look/setup.sh check    # Names what is missing, changes nothing.
apps/unreal/tools/look/setup.sh all      # Hours, nearly all of it Unreal. Safe to run again: finished steps are skipped.
```

`$WORK/app/first/OpenLegend.app` is then the build of the commit you started from. Keep it: it is **Before** in every comparison. `$WORK/app/now/OpenLegend.app` is the one that changes.

## Set up once (Windows + WSL2 Ubuntu)

The game server uses Unix-only checkpoint code and a `.so` language library, so PostgreSQL, the language build, the synced art catalog, the disposable world and the Rust server run inside Ubuntu under WSL2 from a Linux checkout cloned with `core.autocrlf=false` and `core.longpaths=true`. The Unreal Win64 Development client compiles, imports art, cooks and runs natively on Windows with `-RenderOffScreen -nosound` through the non-shipping showcase driver (no visible window, no desktop focus, no real mouse or keyboard input).

1. Install on Windows: Unreal Engine 5.9.0, Visual Studio 2022 or 2026 with the MSVC x64 C++ toolchain and Windows SDK `10.0.26100.0` (see [Windows toolchain](../../README.md#windows)), Python 3.11+, and Node with pnpm. Install in Ubuntu under WSL2: Node with pnpm, Rust, PostgreSQL 18, and the AWS CLI.
2. Developer signs in with `aws login --profile openlegend --region us-east-2` in Ubuntu (needed for the shared art catalog and private S3 uploads; Windows runtime art import fetches public runtime assets over HTTPS) and [allows this computer's address](../../../../docs/asset-workflow.md#add-a-person-or-a-computer).
3. Clone the repository on Windows and in Ubuntu with `-c core.autocrlf=false -c core.longpaths=true` using short paths, choose external work folders with 80 GB+ free on the system drive, and run from PowerShell (always with `-X utf8`):

```powershell
$env:WORK = "C:\OpenLegend-look"          # Set in every new terminal (outside the checkout).
$env:WSL_REPO = '$HOME/OpenLegend'        # Linux checkout inside WSL2 Ubuntu.
$env:WSL_WORK = '$HOME/OpenLegend-look'   # External Linux work folder inside WSL2 Ubuntu.
$env:PGPORT = "5433"                      # Private user-owned PostgreSQL cluster in WSL2.

python -X utf8 apps/unreal/tools/look/win_setup.py check
python -X utf8 apps/unreal/tools/look/win_setup.py all
```

`%WORK%\app\first\Windows\OpenLegend\Binaries\Win64\OpenLegend.exe` is the immutable **Before** build. `%WORK%\app\now\...` is the working build updated by incremental rebuilds.

## Change, look, compare (Windows)

```powershell
python -X utf8 apps/unreal/tools/look/win_build.py art terrain         # Fast shader/material rebuild (~1-2 min).
python -X utf8 apps/unreal/tools/look/win_build.py cpp                 # Fast C++ rebuild (~5-30 s).
python -X utf8 apps/unreal/tools/look/win_build.py editor              # After changing a C++ class/asset type.
python -X utf8 apps/unreal/tools/look/win_build.py cook                # After adding or removing an asset.

python -X utf8 apps/unreal/tools/look/win_world.py start               # Fresh throwaway world; finish with `stop`.
python -X utf8 apps/unreal/tools/look/win_take.py before apps/unreal/tools/look/views/defects.txt apps/unreal/tools/look/views/bark.txt --app "$env:WORK\app\first\Windows\OpenLegend\Binaries\Win64\OpenLegend.exe"
python -X utf8 apps/unreal/tools/look/win_take.py try1 apps/unreal/tools/look/views/defects.txt apps/unreal/tools/look/views/bark.txt
python -X utf8 apps/unreal/tools/look/win_timing.py cmp "$env:WORK\app\first\Windows\OpenLegend\Binaries\Win64\OpenLegend.exe" --after "$env:WORK\app\now\Windows\OpenLegend\Binaries\Win64\OpenLegend.exe"
python -X utf8 apps/unreal/tools/look/win_upload.py "$env:WORK\frames\try1" ASSET_ID "TITLE"
```

## Change, look, compare (macOS)

```sh
cd apps/unreal/tools/look
./build.sh art terrain                    # After a .ush or material edit. Group names are in regenerate_art.py.
./build.sh cpp                            # After a C++ edit.
./build.sh editor && ./build.sh cook      # After adding or removing an asset.

./world.sh start                          # A throwaway world for all pictures. Finish with: ./world.sh stop
./take.sh before-defects views/defects.txt $WORK/app/first/OpenLegend.app
./take.sh try1-defects views/defects.txt  # The current build. Every take needs a new name.
./timing.sh before $WORK/app/first/OpenLegend.app
./timing.sh try1 $WORK/app/now/OpenLegend.app
```

Pictures land in `$WORK/frames/NAME`, logs in `$WORK/logs`. Operations for your own view files are at the top of [client.py](client.py).

| Views                                          | What they show                                                                                     |
| ---------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| [defects.txt](views/defects.txt)               | 16 pictures of ground, slope and meadow: dry, wet in sun, downpour, deep snow, from four cameras   |
| [bark.txt](views/bark.txt)                     | 8 pictures of a trunk and the river rocks in the same weather                                      |
| [night-and-snow.txt](views/night-and-snow.txt) | 8 pictures that must not get worse: rocks in snow, night snowfall, a blizzard, a downpour at night |

`ol.Weather off` in a view file followed by values such as `rain=1 groundWet=1` shows that weather at once, on this screen only. `ol.camera YAW PITCH DISTANCE HEIGHT FOV` places the camera around the player, in degrees and centimetres, and `ol.camera reset` returns it. Both exist in Development builds only.

## Keep evidence

`./upload.sh FOLDER ASSET_ID "TITLE"` stores a finished folder privately in S3 and writes the index that belongs in Git. Files themselves never go into Git. [Rules](../../../../docs/asset-workflow.md)

## What each file does

| File                                                           | Job                                                                         |
| -------------------------------------------------------------- | --------------------------------------------------------------------------- |
| [env.sh](env.sh)                                               | Folders and Unreal settings that every script shares                        |
| [setup.sh](setup.sh)                                           | Everything needed before the first picture                                  |
| [prepare_stage.py](prepare_stage.py)                           | Imports the art once into a project that stays                              |
| [build.sh](build.sh)                                           | Rebuilds only what changed                                                  |
| [regenerate_art.py](regenerate_art.py)                         | Remakes chosen materials without importing all art again                    |
| [world.sh](world.sh), [take.sh](take.sh)                       | A throwaway world, and one background run of the game in it                 |
| [client.py](client.py), [served.py](served.py)                 | Drive the client through a view file, and read the served clock and weather |
| [timing.sh](timing.sh), [gpu_cost.py](gpu_cost.py)             | Graphics cost of each kind of weather against clear spells                  |
| [upload.sh](upload.sh), [study_manifest.py](study_manifest.py) | Private evidence in S3                                                      |
| [win_env.py](win_env.py), [win_setup.py](win_setup.py)         | Windows toolchain/WSL2 helpers and one-time setup                           |
| [win_build.py](win_build.py), [win_world.py](win_world.py)     | Fast Windows incremental rebuilds and WSL2 throwaway world start/stop       |
| [win_take.py](win_take.py), [win_timing.py](win_timing.py)     | Offscreen Windows captures (via Showcase JSON) and two-build GPU timing     |
| [win_upload.py](win_upload.py)                                 | Private S3 evidence upload from Windows through WSL2 Ubuntu                 |
