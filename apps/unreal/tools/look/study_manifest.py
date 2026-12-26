"""List a finished folder of evidence for a private upload.
Usage: python3 -I study_manifest.py FOLDER ASSET_ID "TITLE" COMMIT OUT.manifest.json     (OUT must be new and outside FOLDER)
The folder must not change afterwards: the list holds every file's hash. Only our own captures: never pictures of other games."""
import hashlib, json, os, sys
from pathlib import Path
folder, asset, title, commit, out = sys.argv[1:6]
TYPES = {'png': 'image/png', 'jpg': 'image/jpeg', 'mp4': 'video/mp4', 'wav': 'audio/wav', 'csv': 'text/csv', 'txt': 'text/plain',
         'md': 'text/markdown', 'json': 'application/json', 'jsonl': 'application/x-ndjson', 'gz': 'application/gzip',
         'py': 'text/x-python', 'sh': 'text/x-shellscript', 'cpp': 'text/x-c++src'}
files = {}
for here, _, names in sorted(os.walk(folder)):
    for name in sorted(names):
        path = os.path.join(here, name)
        with open(path, 'rb') as f: digest = hashlib.file_digest(f, 'sha256').hexdigest()
        rel = Path(path).relative_to(folder).as_posix()
        files[rel] = {'sha256': digest, 'bytes': os.path.getsize(path),
            'mediaType': TYPES[name.rsplit('.', 1)[-1]], 'boundary': 'art-studies', 'accessDomain': 'curated-private'}
manifest = {'kind': 'study', 'identity': {'owner': {'kind': 'collection', 'id': 'art-studies'}, 'assetId': asset},
    'files': files, 'dependencies': [], 'rightsEvidence': ['project-authored-' + asset],
    'metadata': {'title': title, 'purpose': 'Evidence kept for whoever continues this work',
        'scope': 'Private. Captures of development worlds only', 'sourceCommit': commit,
        'sourceRights': 'Captures of Open Legend with its already licensed art. No third-party pictures.'}}
manifest['identity']['revisionId'] = 'sha256-' + hashlib.sha256(json.dumps(manifest, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
with open(out, 'x', encoding='utf-8') as f: json.dump(manifest, f, indent=1, ensure_ascii=False)
print(json.dumps({'revisionId': manifest['identity']['revisionId'], 'files': len(files), 'bytes': sum(r['bytes'] for r in files.values()), 'manifestBytes': os.path.getsize(out)}))
