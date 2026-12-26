# Weather evidence — December 26, 2026

What the finished first build of [weather](../../../docs/features/weather/README.md) looks and sounds like, and what it costs. Developer asked for the upload so that whoever continues [making it more realistic](../../../docs/maintainers/weather.md#realism) has everything. Nothing here is an approved look. Developer called the falling snow and rain great, and the snow on sides, the wet bark and the ground fake.

**Private in S3.** Bucket role `art-studies`, access `curated-private`. The [index](weather-evidence.index.json) names the exact release and every file with its SHA-256. No file is in Git.

## Get the files

From a computer set up for the [shared art records](../../../docs/asset-workflow.md#shared-asset-authority) (sign-in, certificate and allowed address), run in the repository root:

```sh
pnpm assets workspace --all --index art-direction/studies/2026-12-26-weather/weather-evidence.index.json --output /absolute/folder/outside/the/repository
```

Use `--prefix pictures/defects` in place of `--all` for one folder. Everything is 2 GB. Restore one folder at a time: two restores at once clash. The archive's own `README.md` describes every folder. Skip its `tools.tar.gz`, which only ran on the computer that made it: the [look kit](../../../apps/unreal/tools/look/README.md) replaces it.

## Look at these first

Paths are inside the archive. All pictures are 1920 × 1080, at High, from commit `bad2039d0` unless its README says otherwise.

| Question                                         | Files                                                                                                  |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| Why does the snow look painted on?               | `pictures/defects/32_snow_low.png`, `33_snow_path_close.png`, `34_snow_other_way.png`, `pictures/bark/31_snow_280.png` (rocks), `32_snow_320.png` (trunk) |
| Why does wet ground look like plastic?           | `pictures/defects/13_wet_sun_path_close.png` beside the dry `03_dry_path_close.png`, and `12_wet_sun_low.png` |
| Why does wet bark look like plastic?             | `pictures/bark/12_wet_sun_320.png` beside `02_dry_320.png`                                             |
| Is the ground smooth when dry too?               | `pictures/defects/02_dry_low.png`                                                                      |
| What must not get worse?                         | `pictures/six/`, `pictures/last-looks/`, `films/storm-flash-final.mp4`, `films/blizzard-final.mp4`      |
| What does a strike look like from start to scar? | `films/strike-low-final.mp4`, `films/strike-usual-camera.mp4`                                          |
| What does the weather sound like?                | `sounds/` (sixteen samples, not yet judged by ear)                                                     |
| What does it cost?                               | `measurements/client/gpu-4` beside `measurements/client/gpu-base-2`, summarized in the [tracker](../../../docs/maintainers/weather.md#unreal-client-december-25-2026) |
| How do I take the same pictures? | The [look kit](../../../apps/unreal/tools/look/README.md): `views/defects.txt` and `views/bark.txt` |

## Views to repeat

`defects` has 16 and `bark` has 8. Number tens give the weather: `0x` dry, `1x` wet in sun, `2x` downpour, `3x` deep snow. In `defects`, ones give the camera: 1 usual, 2 low, 3 path close up, 4 low the other way. In `bark`, names ending in 280 look at the rocks by the river and 320 at a trunk.

Pictures of other games are not in this archive. [Reference pictures](../../../docs/research/weather/reference-pictures.md) links them where their owners publish them.
