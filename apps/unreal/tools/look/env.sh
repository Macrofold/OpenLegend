# Settings for the look kit. Every script here sources this file. See README.md.
# WORK is a folder outside every Git checkout with about 60 GB free. All builds, worlds and pictures go there.
KIT=${${(%):-%x}:A:h}
export REPO=${KIT:h:h:h:h}
[ -n "${WORK:-}" ] || { echo "Set WORK to a folder outside the checkout, for example: export WORK=\$HOME/OpenLegend-look"; exit 2; }
export ENGINE_ROOT=${ENGINE_ROOT:-/Users/Shared/Epic Games/UE_5.9}
export DEVELOPER_DIR=${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}
mkdir -p $WORK/{tmp,run,logs,frames,worlds,app}
export TMPDIR=$WORK/tmp CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$WORK/cargo}
# A private asset cache server. The default one is shared, and an editor started here could shut down another session's.
export UE_ZenDataPath=$WORK/zen
# Compile and shader workers. Each needs one to two gigabytes of memory. They run at normal priority: below it, a busy
# Mac gives them almost nothing. MAX_JOBS=2 in front of a command holds it lower.
CORES=$(sysctl -n hw.ncpu); export JOBS=${MAX_JOBS:-$(( CORES > 4 ? CORES / 2 : 2 ))}
export UnrealBuildTool_BuildConfiguration__MaxParallelActions=$JOBS CARGO_BUILD_JOBS=$JOBS
export UE_CmdLineArgs="-ini:Engine:[Zen.AutoLaunch]:bDesiredPortFromDataPath=True -ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=$(( CORES - JOBS )) -ini:Engine:[DevOptions.Shaders]:WorkerProcessPriority=0"
# The local copy of the art records that setup.sh makes, and the server it builds.
export CATALOG=${CATALOG:-open_legend_art_catalog} SERVER=${SERVER:-$CARGO_TARGET_DIR/release/openlegend-game-server}
PROJECT=$WORK/stage/project IMPORTER=$WORK/stage/importer APP=$WORK/app/now/OpenLegend.app L=$WORK/logs
ED="$ENGINE_ROOT/Engine/Binaries/Mac"
room() {  # Unreal's memory overflow grows on the system disk. Refuse to start when that is nearly full.
  local free=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
  [ $free -ge ${MIN_FREE_GB:-$1} ] || { echo "Only $free GB free on the system disk; this step wants ${MIN_FREE_GB:-$1}"; exit 4; }; }
