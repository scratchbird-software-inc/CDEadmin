#!/usr/bin/env python3
"""Copy the documentation screenshots (docs/screenshots) to where each deliverable needs its own copy: the wiki (wiki/images) and the website (website/assets/screenshots).

The README uses docs/screenshots directly.  The wiki is a separate repository and the website is deployed from its own branch, so each needs the files beside it.  Only files that a page
actually references are copied, so a screenshot nobody uses is not published.   python3 tools/sync_doc_images.py
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'docs/screenshots'
TARGETS = ((ROOT / 'wiki', ROOT / 'wiki/images', ('*.md',)), (ROOT / 'website', ROOT / 'website/assets/screenshots', ('*.html',)))


def main() -> int:
    missing = 0
    for base, dest, patterns in TARGETS:
        used = set()
        for pattern in patterns:
            for page in base.glob(pattern):
                used |= set(re.findall(r'(?:images|screenshots)/([0-9A-Za-z_.-]+\.png)', page.read_text(encoding='utf-8')))
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.glob('*.png'):
            if old.name not in used:
                old.unlink()                                         # an image no page uses is not kept
        for name in sorted(used):
            if (SRC / name).exists():
                shutil.copy2(SRC / name, dest / name)
            else:
                print(f'MISSING {name} (used in {base.name})')
                missing += 1
        print(f'{base.name}: {len(used)} images -> {dest.relative_to(ROOT)}')
    return 1 if missing else 0


if __name__ == '__main__':
    raise SystemExit(main())
