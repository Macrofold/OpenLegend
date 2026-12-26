#!/bin/zsh
# Keep a finished folder of our own evidence privately in S3, and write its index into the repository.
#   upload.sh FOLDER ASSET_ID "TITLE"      e.g. upload.sh $WORK/evidence 2026-12-28-weather-realism "Weather realism, first round"
#   The index lands in art-direction/studies/ASSET_ID/ and is committed; the files never are. Give the study a README.md too.
#   FOLDER must not change afterwards. Run the same command again after an interruption: files already sent are only checked.
# Needs the AWS sign-in. Private only: making anything public needs Developer's yes. Never upload pictures of other games.
source ${0:A:h}/env.sh; set -eu
[ -n "${3:-}" ] || { sed -n 2,6p $0; exit 2; }
FOLDER=${1:A} ASSET=$2 TITLE=$3 INDEX=$REPO/art-direction/studies/$2/$2.index.json M=$WORK/uploads/$2.manifest.json LOG=$L/upload-$2.log
WHERE=(--manifest $M --boundary art-studies --domain curated-private)
mkdir -p ${M:h} ${INDEX:h}; cd $REPO
if [ ! -f $M ]; then
  python3 -I $KIT/study_manifest.py $FOLDER $ASSET $TITLE $(git rev-parse HEAD) $M
  { pnpm -s assets prepare $WHERE && pnpm -s assets initialize $WHERE &&
    pnpm -s assets approve $WHERE --use private-study,offline,recovery --evidence project-authored-$ASSET; } > $LOG 2>&1 ||
    { tail -3 $LOG; mv $M $M.failed-$(date +%s); exit 1; }
fi
pnpm -s assets publish $WHERE --operation $ASSET --source-root $FOLDER >> $LOG 2>&1 || { tail -2 $LOG; exit 1; }
pnpm -s assets prepare $WHERE > $WORK/run/$ASSET.reference.json 2>> $LOG
python3 -I - $M $WORK/run/$ASSET.reference.json $INDEX <<'PY'
import json, re, sys
manifest, prepared, index = json.load(open(sys.argv[1])), open(sys.argv[2]).read(), sys.argv[3]
sha = re.search(r'"manifestSha256"\s*:\s*"([0-9a-f]{64})"', prepared).group(1)
json.dump({'release': {**manifest['identity'], 'manifestSha256': sha}, 'files': manifest['files']}, open(index, 'w'), indent=2)
print(f"{len(manifest['files'])} files are in S3; index written to {index}")
PY
pnpm -s exec prettier --write $INDEX > /dev/null
