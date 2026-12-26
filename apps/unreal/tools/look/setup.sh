#!/bin/zsh
# Prepare a Mac to change the Unreal client and see the result quickly. Each step is skipped once it has succeeded.
#   setup.sh check     what is missing on this Mac, without changing anything
#   setup.sh all       everything below, in order
#   setup.sh packages | language | catalog | server | stage | client
# The first full run takes hours, nearly all of it Unreal importing art, compiling and cooking. See README.md.
source ${0:A:h}/env.sh; set -eu
T0=$SECONDS; say() { echo "[$(( SECONDS - T0 ))s] $*"; }
check() {
  local bad=0; need() { if eval "$2" > /dev/null 2>&1; then echo "ok       $1"; else echo "MISSING  $1: $3"; bad=1; fi; }
  need "Apple chip" '[ $(uname -m) = arm64 ]' "this kit builds for Macs with an Apple chip. Elsewhere use apps/unreal/README.md"
  need "Unreal Engine 5.9.0" 'grep -q "\"MinorVersion\": 9" "$ENGINE_ROOT/Engine/Build/Build.version"' "install it, or set ENGINE_ROOT"
  need "Xcode and Metal tools" 'xcodebuild -checkFirstLaunchStatus && xcrun --sdk macosx --find metal' "see apps/unreal/README.md"
  need "PostgreSQL on 127.0.0.1" 'psql postgresql://127.0.0.1/postgres -Atc "select 1"' "start a local server where you may create databases"
  need "pnpm, cargo, python3" 'which pnpm cargo python3 && python3 -c "import sys; assert sys.version_info >= (3, 11)"' "see README.md in the repository root"
  need "Python packages" 'python3 -c "import PIL, numpy, fontTools, brotli"' 'python3 -m pip install "fonttools[woff]" Pillow numpy'
  need "Chrome or Chromium" 'ls -d "/Applications/Google Chrome.app" || ls -d $HOME/Library/Caches/ms-playwright/chromium-*' "pnpm exec playwright install chromium"
  need "AWS sign-in" 'aws sts get-caller-identity --profile openlegend --region us-east-2' "the owner runs: aws login --profile openlegend --region us-east-2"
  need "database certificate" '[ -s $HOME/.postgresql/rds-global-bundle.pem ]' "docs/asset-workflow.md, Shared asset authority, step 2"
  need "60 GB free in WORK" '[ -d $WORK/stage ] || [ $(df -g $WORK | awk "NR==2{print \$4}") -ge 60 ]' "choose another disk"
  return $bad; }
packages() { (cd $REPO && pnpm install --frozen-lockfile > $L/packages.log 2>&1) || { tail -5 $L/packages.log; exit 1; }; say "packages installed"; }
language() {
  # Text rules shared by server and tools, built from two public source archives. The script checks their hashes.
  if [ -f $WORK/language/language.json ]; then say "language is ready"; return; fi
  local d=$WORK/run/language-source; mkdir -p $d
  curl -sSfL -o $d/node.tar.xz https://nodejs.org/dist/v22.23.2/node-v22.23.2.tar.xz
  curl -sSfL -o $d/icu.tgz https://github.com/unicode-org/icu/releases/download/release-78.2/icu4c-78.2-sources.tgz
  OPEN_LEGEND_BUILD_JOBS=$JOBS bash $REPO/scripts/rust-game-server-language.sh $d/node.tar.xz $d/icu.tgz $WORK/language > $L/language.log 2>&1 ||
    { tail -5 $L/language.log; exit 1; }
  say "language built"; }
catalog() {
  # A local copy of the records that say which art the game may use. Needs the AWS sign-in and an address the owner allowed.
  if psql postgresql://127.0.0.1/$CATALOG -Atc "select 1 from open_legend.asset_revisions limit 1" 2>&1 | grep -qx 1; then say "catalogue is ready"; return; fi
  psql postgresql://127.0.0.1/postgres -Atc "select 1 from pg_database where datname='$CATALOG'" | grep -q 1 || createdb -h 127.0.0.1 $CATALOG
  (cd $REPO && OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1/$CATALOG" pnpm -s assets sync > $L/catalog.log 2>&1) || { tail -5 $L/catalog.log; exit 1; }
  say "catalogue copied"; }
server() { (cd $REPO/native && cargo build --release --locked -p openlegend-game-server --message-format short > $L/server.log 2>&1) || { grep -E "^error" $L/server.log; exit 1; }; say "server built"; }
stage() {
  if [ -f $WORK/stage/receipt.json ]; then say "art is imported"; return; fi
  room 15; [ ! -d $WORK/stage ] || { echo "$WORK/stage is unfinished. Look at $L/art-import.log, remove that folder and run this again"; exit 1; }
  python3 -B $KIT/prepare_stage.py; say "art imported"; }
client() {
  if [ -d $WORK/app/first ]; then say "the first build is ready"; return; fi
  room 15; $KIT/build.sh first; }
case ${1:-} in
  check|packages|language|catalog|server|stage|client) $1 ;;
  all) check; packages; language; catalog; server; stage; client; say "ready: the first build is in $WORK/app/first" ;;
  *) sed -n 2,7p $0; exit 2 ;;
esac
