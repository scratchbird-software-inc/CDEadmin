"""The whole DDN conformance set against the server-side renderer (numbers within 0.02).

Cases listed in KNOWN_DIFFERENT are findings reported to the DDN owner (docs: ddn-change-requests/RENDERING_FINDINGS_AND_DATA_NEEDS.md); every other case
must match, so a change that breaks one fails here, and a fix to a known case makes the second test ask for its removal from the list.
"""
import collections
import glob
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402
from pgadmin.cdeadmin.ddn_render.card import absolute  # noqa: E402

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))
TOLERANCE = 0.02
# 383: the reference scene wraps its caption with an estimated width (length x size x 0.58) because its measure pass never asked for the final
# strings; ScratchRobin wraps with the font. Reported in RENDERING_FINDINGS_AND_DATA_NEEDS.md (word cloud caption).
KNOWN_DIFFERENT = {'383', '006', '010', '055', '076', '131', '147', '153', '157', '158', '160', '176', '177'}
# Open renderer work, not yet reported as differences in the geometry: DDN specified the matrices (RACI, CRUD, relationships, heatmap, strategy
# matrices, story map), the maps (outlines, symbols, choropleths) and one more timeline case on 2026-12-11 and 12; the server-side renderer does not
# implement them yet (docs/ALPHA400_FINDINGS.md, finding 119). Each case leaves this list when it matches (the second test asks for it).
NOT_YET_IMPLEMENTED = {
    '387', '388', '389', '390', '391', '393', '394', '395', '396', '397',
    '398', '399', '400', '401', '402', '403', '404', '405', '406', '407',
    '408', '409', '410', '411', '412', '413', '416', '417', '418', '420',
    '421', '422', '425', '426', '443', '453', '454', '455', '456', '457',
    '458', '459', '460', '461', '462', '463', '464', '466', '467', '468',
    '469', '470', '471', '472', '473', '474', '475', '476', '477', '478',
    '479', '480', '481', '484', '485', '486', '487',
}
KNOWN_DIFFERENT = KNOWN_DIFFERENT | NOT_YET_IMPLEMENTED


def close(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= TOLERANCE
    if isinstance(a, str) and isinstance(b, str) and re.search(r'\d', a):
        ta, tb = re.findall(r'-?\d+\.?\d*|[A-Za-z]', a), re.findall(r'-?\d+\.?\d*|[A-Za-z]', b)
        return len(ta) == len(tb) and all(x == y or (re.match(r'-?\d', x) and re.match(r'-?\d', y) and abs(float(x) - float(y)) <= TOLERANCE) for x, y in zip(ta, tb))
    return a == b


def norm(v):
    if isinstance(v, float):
        return round(v, 3)
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items() if k not in ('id', 'fontKey')}
    if isinstance(v, list):
        return [norm(x) for x in v]
    return v


def keyed(items):
    counts, out = collections.Counter(), {}
    for item in items:
        key = (item['target'], item['layer'], counts[(item['target'], item['layer'])])
        counts[(item['target'], item['layer'])] += 1
        out[key] = item
    return out


def verdict(name):
    reference = json.load(open(CONFORMANCE / 'scenes' / (name + '.scene.json')))['items']
    mine = keyed(scene.build_scene(open(CONFORMANCE / 'ddn' / (name + '.ddn')).read())['items'])
    wanted = keyed(reference)
    if any(k not in mine for k in wanted):
        return 'count'
    return 'ok' if all(close(norm(absolute(a)['primitives']), norm(absolute(mine[k])['primitives'])) for k, a in wanted.items()) else 'diff'


@unittest.skipUnless(CONFORMANCE.is_dir(), 'the DDN conformance set is not checked out')
class ConformanceSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {os.path.basename(f)[:-4]: verdict(os.path.basename(f)[:-4]) for f in sorted(glob.glob(str(CONFORMANCE / 'ddn' / '*.ddn')))}

    def test_every_case_outside_the_known_findings_matches(self):
        failing = sorted(n for n, v in self.results.items() if v != 'ok' and n[:3] not in KNOWN_DIFFERENT)
        self.assertEqual(failing, [])

    def test_a_known_finding_that_now_matches_leaves_the_list(self):
        fixed = sorted(n for n, v in self.results.items() if v == 'ok' and n[:3] in KNOWN_DIFFERENT)
        self.assertEqual(fixed, [], 'remove these from KNOWN_DIFFERENT')


if __name__ == '__main__':
    unittest.main()
