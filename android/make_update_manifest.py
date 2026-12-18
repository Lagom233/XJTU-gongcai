"""Create the public, compact index for APK content updates."""

import json
import re
from hashlib import sha1
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if not (ROOT / 'index.html').exists():
    ROOT = ROOT / 'materials-github-sync'
IMAGE_PATH = re.compile(r'figures/[A-Za-z0-9_.-]+\.(?:webp|png|jpe?g)\Z')
DATA_IDS = ('course', 'terms', 'exam-bank', 'mistake-slides', 'kp-supplements', 'kb-data')


def git_blob(data):
    return sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def main():
    page = (ROOT / 'index.html').read_bytes()
    text = page.decode('utf-8')
    available = set(json.loads((ROOT / 'offline-assets.json').read_text(encoding='utf-8')))
    paths = sorted(available)
    if not paths or any(not IMAGE_PATH.fullmatch(path) for path in paths):
        raise ValueError('offline-assets.json contains an invalid image path')
    sizes, hashes = {}, {}
    for name in paths:
        data = (ROOT / name).read_bytes()
        sizes[name], hashes[name] = len(data), git_blob(data)
    manifest = {
        'indexSha': git_blob(page),
        'indexSize': len(page),
        'figureSizes': sizes,
        'figureShas': hashes,
    }
    output = ROOT / 'app-update.json'
    output.write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    print(f'Wrote {output} ({output.stat().st_size} bytes; {len(paths)} figures)')


if __name__ == '__main__':
    main()
