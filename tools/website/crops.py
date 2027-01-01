#!/usr/bin/env python3
"""Cut the small pictures of the website out of the program's real screenshots: ``python3 tools/website/crops.py``.

A whole window made small cannot be read, so the pages show a part of it at its own size. Run this again when a screenshot is taken again.
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / 'website/assets/crops'
TREE = (64, 212, 584, 990)
CROPS = {
    # name: (screenshot, left, top, right, bottom)
    'six-postgresql': ('53-postgresql-table-menu', *TREE),
    'six-mysql': ('56-mysql-table-menu', *TREE),
    'six-mariadb': ('60-mariadb-table-menu', *TREE),
    'six-firebird': ('65-firebird-table-menu', *TREE),
    'six-sqlite': ('70-sqlite-table-menu', *TREE),
    'six-duckdb': ('75-duckdb-table-menu', *TREE),
    'task-explore': ('09-data-viewer', 584, 212, 1224, 612),
    'task-ask': ('10-sql-editor', 584, 212, 1224, 612),
    'task-design': ('31-erd-frappe-books', 560, 330, 1200, 730),
    'task-answer': ('17-analytics-dashboard', 330, 392, 970, 792),
    'task-move': ('12-schema-comparison', 64, 296, 704, 696),
    'task-watch': ('49-mysql-database-dashboard', 594, 222, 1234, 622),
}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, (screenshot, *box) in CROPS.items():
        Image.open(ROOT / 'wiki/images' / ('%s.png' % screenshot)).convert('RGB').crop(tuple(box)).save(OUT / ('%s.webp' % name), quality=86, method=6)


if __name__ == '__main__':
    main()
