# Change how the world looks, and see it

Build the game once on your own Mac, then change a shader or the C++ and photograph the result in minutes, always in the background. Made for the [weather look](../../../../docs/projects/weather-tech-design.md#how-to-change-and-check-the-look), and useful for any change to ground, bark, plants, water or sky. A release build still goes through [package.py](../../README.md#build-the-first-slice).

It runs on Macs with an Apple chip only. The project has no background driver for Windows.

## Set up once

1. Install what the [client](../../README.md) and the [repository](../../../../README.md) need: Unreal Engine 5.9.0, Xcode, Node with pnpm, Rust, Python 3.11 or newer, and PostgreSQL on this Mac.
2. Developer does two things that an agent cannot: sign in with `aws login --profile openlegend --region us-east-2`, and [allow this computer's address](../../../../docs/asset-workflow.md#add-a-person-or-a-computer) at the shared art records. Both are needed for the art records and for private pictures in S3.
3. Choose a work folder outside every checkout, on a disk with 60 GB free, and run:

```sh
export WORK=$HOME/OpenLegend-look        # Set it in every new terminal.
apps/unreal/tools/look/setup.sh check    # Names what is missing, changes nothing.
apps/unreal/tools/look/setup.sh all      # Hours, nearly all of it Unreal. Safe to run again: finished steps are skipped.
```

`$WORK/app/first/OpenLegend.app` is then the build of the commit you started from. Keep it: it is **Before** in every comparison. `$WORK/app/now/OpenLegend.app` is the one that changes.

## Change, look, compare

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
