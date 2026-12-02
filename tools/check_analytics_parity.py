#!/usr/bin/env python3
"""Structural check of the Analytics parity matrix (docs/ANALYTICS_MODULE.md, section 5).

Checks that every AN-<area>-<nn> row is unique, has a valid disposition, that the rows of an area are numbered without gaps, and
that every AN- id mentioned elsewhere in the document exists.  It is structural: it does not test the behaviour a row describes.

    python3 tools/check_analytics_parity.py [--table]      # exit 0 when clean
"""
import re
import sys
from pathlib import Path

DOC = Path(__file__).resolve().parents[1] / 'docs/ANALYTICS_MODULE.md'
DISPOSITIONS = {'Keep', 'Adapt', 'Replace', 'Defer', 'Drop'}
ROW = re.compile(r'^\|\s*(AN-[A-Z]+-\d{2})\s*\|(.*)\|\s*$')


def main(table=False):
    text = DOC.read_text(encoding='utf-8')
    rows, problems = {}, []
    in_matrix = False
    for line in text.splitlines():
        if line.startswith('## 5. '):
            in_matrix = True
        elif line.startswith('## ') and in_matrix:
            in_matrix = False
        m = ROW.match(line) if in_matrix else None
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        rid = cells[0]
        if rid in rows:
            problems.append(f'{rid}: duplicate row')
        disp = next((c for c in cells if c in DISPOSITIONS), None)
        if disp is None:
            problems.append(f'{rid}: no valid disposition ({", ".join(sorted(DISPOSITIONS))})')
        rows[rid] = disp
    by_area = {}
    for rid in rows:
        area, number = rid.rsplit('-', 1)
        by_area.setdefault(area, []).append(int(number))
    for area, numbers in by_area.items():
        if sorted(numbers) != list(range(1, len(numbers) + 1)):
            problems.append(f'{area}: ids are not 1..{len(numbers)} without gaps: {sorted(numbers)}')
    mentioned = set(re.findall(r'\bAN-[A-Z]+-\d{2}\b', text))
    for rid in sorted(mentioned - set(rows)):
        problems.append(f'{rid}: mentioned but has no row')
    counts = {}
    for disp in rows.values():
        counts[disp] = counts.get(disp, 0) + 1
    print(f'{len(rows)} rows in {len(by_area)} areas; dispositions: ' + ', '.join(f'{k} {v}' for k, v in sorted(counts.items())))
    if table:
        for area in sorted(by_area):
            print(f'  {area}: {len(by_area[area])}')
    for p in problems:
        print('PROBLEM', p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main('--table' in sys.argv))
