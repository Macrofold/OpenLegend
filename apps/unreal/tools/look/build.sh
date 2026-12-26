#!/bin/zsh
# Rebuild the staged client from the checkout's CURRENT files, committed or not. Only what changed is rebuilt.
#   build.sh art NAME...  after editing import_current_art.py or a .ush file: remake those materials and pack them. Minutes.
#                         Names are in regenerate_art.py: terrain trunk canopy weather plants reveal fire
#   build.sh cpp          after editing C++ or a runtime .usf shader: compile the game
#   build.sh editor       before `cook`, after changing a C++ class or asset type the editor must know
#   build.sh cook         after adding or removing an asset: full cook step and packing. Much slower than `art`
#   build.sh first        the first complete build, through setup.sh
# The result is $WORK/app/now/OpenLegend.app. Copy it (cp -cR, no extra space) to keep a "before" for comparison.
source ${0:A:h}/env.sh; set -eu
UAT="$ENGINE_ROOT/Engine/Build/BatchFiles/RunUAT.sh" U=$WORK/uat
T0=$SECONDS; stamp() { echo "[$(( SECONDS - T0 ))s] $*"; }
[ -f $WORK/stage/receipt.json ] || { echo "Run setup.sh first: nothing is staged in $WORK/stage"; exit 1; }
assets() { (cd $PROJECT/Content && find . -name '*.uasset' | sort | shasum | cut -c1-40); }
sync_source() {  # By content, not time: only files that really changed recompile.
  rsync -rc --delete $REPO/apps/unreal/Source/ $PROJECT/Source/
  rsync -rc --exclude look $REPO/apps/unreal/tools/ $PROJECT/tools/; }
keep_headers() {
  # After linking, Unreal's build tool writes a small Xcode project and changes the shared header settings on the way.
  # The next build would then recompile everything. The settings really used stay beside them as .old, so put those back.
  local f
  for f in $PROJECT/Intermediate/Build/Mac/arm64/OpenLegend/Development/*/SharedPCH*.rsp(N); do
    if [[ $f -nt $PROJECT/Binaries/Mac/OpenLegend && -f $f.old && $PROJECT/Binaries/Mac/OpenLegend -nt $f.old ]]; then mv $f.old $f; fi
  done; }
compile() {
  keep_headers; mkdir -p $PROJECT/Saved/UnrealBuildTool
  print -r -- '<?xml version="1.0" encoding="utf-8" ?><Configuration xmlns="https://www.unrealengine.com/BuildConfiguration"><ParallelExecutor><ProcessPriority>Normal</ProcessPriority></ParallelExecutor></Configuration>' \
    > $PROJECT/Saved/UnrealBuildTool/BuildConfiguration.xml
  # UE_BUILD_FROM_XCODE=1 skips wrapping the program in an Xcode app, which can take longer than the compile.
  UE_BUILD_FROM_XCODE=1 "$ENGINE_ROOT/Engine/Build/BatchFiles/Mac/Build.sh" $1 Mac Development -Project=$PROJECT/OpenLegend.uproject \
    ${2:-} -NoUBA -NoMutex -architecture=arm64 -MaxParallelActions=$JOBS -log=$L/compile-$1.log > $L/compile-$1.out 2>&1 ||
    { grep -iE "error" $L/compile-$1.out | head -40; exit 1; }; }
package() {  # Unreal's own packager, with a private log and settings folder so it never shares files with another run.
  mkdir -p $U/Logs
  env uebp_UATMutexNoWait=1 uebp_EngineSavedFolder=$U uebp_LogFolder=$U/Logs "$UAT" BuildCookRun -nocompileuat -unattended -nop4 \
    -utf8output -nosign -project=$PROJECT/OpenLegend.uproject -target=OpenLegend -targetplatform=Mac -clientarchitecture=arm64 \
    -clientconfig=Development -map=/Engine/Maps/Entry -cook -stage -pak -iostore -nodebuginfo "$@" > $L/package.out 2>&1 ||
    { grep -iE "error:" $L/package.out | head -30; exit 1; }
  assets > $WORK/run/packed-assets; }
place() { cp -c $PROJECT/Saved/StagedBuilds/Mac/OpenLegend/Content/Paks/* $APP/Contents/UE/OpenLegend/Content/Paks/; stamp "content placed in $APP"; }
first() {
  [ ! -e $WORK/app/first ] && [ ! -e $APP ] || { echo "$WORK/app already holds a build"; exit 1; }
  package -build -package -archive -archivedirectory=$WORK/run/archive -ubtargs=-NoUBA
  local made=($WORK/run/archive/**/OpenLegend.app(N))
  (( ${#made} == 1 )) || { echo "Expected one app in $WORK/run/archive, found ${#made}"; exit 1; }
  mkdir -p $WORK/app/first ${APP:h}; mv $made $WORK/app/first/; cp -cR $WORK/app/first/OpenLegend.app $APP; stamp "first build ready"; }
cpp() { sync_source; compile OpenLegend -skipdeploy; cp -c $PROJECT/Binaries/Mac/OpenLegend $APP/Contents/MacOS/OpenLegend; stamp "program placed in $APP"; }
editor() { sync_source; compile OpenLegendEditor; stamp "editor module compiled"; }
cook() { sync_source; package -skipbuild -cookincremental; place; }
recook() {
  # The packager's own cook and pack commands without its slow staging step. They reuse file lists that `first` and `cook`
  # write, so this only works while the set of assets is the same.
  local C=$PROJECT/Saved/Cooked/Mac S=$PROJECT/Saved/StagedBuilds/Mac/OpenLegend/Content/Paks
  [ "$(assets)" = "$(cat $WORK/run/packed-assets)" ] || { echo "Assets were added or removed since the last full cook; use: build.sh cook"; exit 1; }
  "$ED/UnrealEditor-Cmd" $PROJECT/OpenLegend.uproject -run=Cook -Map=/Engine/Maps/Entry -TargetPlatform=Mac -unversioned -iterate -fileopenlog \
    -abslog=$L/recook.log -stdout -CrashForUAT -unattended -NoLogTimes > $L/recook.out 2>&1 || { grep -E "Error:" $L/recook.out | head -30; exit 1; }
  stamp "cooked"
  rm -f $PROJECT/Saved/StagedBuilds/Mac/OpenLegend/Content/Paks/*(N)   # The packer refuses to replace an earlier pack.
  local X=(-cryptokeys=$C/OpenLegend/Metadata/Crypto.json -unattended -compressionformats=Oodle -compresslevel=4 -compressmethod=Kraken -ProjectStore=$C/ue.projectstore -platform=Mac)
  { "$ED/UnrealPak" $PROJECT/OpenLegend.uproject IoStore -StartZenServerForStage -SponsorProcessID=$$ -ProjectStore=$C/ue.projectstore -unattended &&
    "$ED/UnrealPak" $PROJECT/OpenLegend.uproject $X -CreateMultiple=$U/Logs/PakCommands.txt &&
    "$ED/UnrealPak" $PROJECT/OpenLegend.uproject $PROJECT/OpenLegend.uproject -CreateGlobalContainer=$S/global.utoc -CookedDirectory=$C \
      -Commands=$U/Logs/IoStoreCommands.txt $X -compressionMinBytesSaved=1024 -compressionMinPercentSaved=5 \
      -WriteBackMetadataToAssetRegistry=Disabled; } > $L/repack.out 2>&1 || { grep -E "Error:" $L/repack.out | head -30; exit 1; }
  stamp "packed"; place; }
case ${1:-} in
  first|cpp|editor|cook) room 10; $1 ;;
  art) shift; room 10; sync_source; python3 -B $KIT/regenerate_art.py "$@"; stamp "materials remade"; recook ;;
  *) sed -n 2,9p $0; exit 2 ;;
esac
