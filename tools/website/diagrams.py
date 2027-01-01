#!/usr/bin/env python3
"""Draw the website's diagrams with Studio's own renderer.

    PYTHONPATH=web python tools/website/diagrams.py            draw every website/assets/diagrams/*.sbnd
    PYTHONPATH=web python tools/website/diagrams.py --check    fail when a drawing is out of date

The ``.sbnd`` files are the source, and the ``.svg`` beside each one is made from it. ``build.py`` puts the drawing in a page (``@@diagram name | label | caption@@``) and needs
only Python; this program needs the packages of Studio. Labels in a drawing stay English, so the page says the same in text that is translated.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / 'website/assets/diagrams'


def drawn(path: Path) -> str:
    sys.path[:0] = [str(ROOT / 'web')] * (str(ROOT / 'web') not in sys.path)
    from pgadmin.cdeadmin.ddn_render import painter, scene
    made = scene.build_scene(path.read_text(encoding='utf-8'), 'view')
    wrong = [d.get('message') or d.get('code') for d in made['diagnostics'] if d.get('severity') in ('error', 'warning')]
    if wrong:
        raise SystemExit('%s: %s' % (path.name, '; '.join(wrong)))
    # The page has its own heading and caption, so the frame of the view and the marks for the design status are left out.
    made['items'] = [{**i, 'primitives': [x for x in i.get('primitives') or () if 'sbn-design-status' not in (x.get('paint') or {})]} for i in made['items'] if i.get('layer') != 'views']
    boxes = [i['bounds'] for i in made['items']]
    left, top = min(b['x'] for b in boxes) - 2, min(b['y'] for b in boxes) - 2
    made['bounds'] = {'x': left, 'y': top, 'width': max(b['x'] + b['width'] for b in boxes) + 2 - left, 'height': max(b['y'] + b['height'] for b in boxes) + 2 - top}
    return painter.draw_scene(made).strip() + '\n'


def main() -> int:
    old = []
    for path in sorted(FOLDER.glob('*.sbnd')):
        out, svg = path.with_suffix('.svg'), drawn(path)
        if not out.is_file() or out.read_text(encoding='utf-8') != svg:
            old.append(out.name)
            if '--check' not in sys.argv:
                out.write_text(svg, encoding='utf-8')
    print('%s: %s' % ('out of date' if '--check' in sys.argv else 'drawn', ', '.join(old) or 'none'))
    return 1 if old and '--check' in sys.argv else 0


if __name__ == '__main__':
    sys.exit(main())
