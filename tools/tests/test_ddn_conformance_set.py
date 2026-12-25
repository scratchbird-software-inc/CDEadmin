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
# Cases 383 and 010 matched after the 2026-12-16 refresh (DDN revision 0e72a0af0) and left the list, as did 397, 398, 404, 426, 443 and 477 below.
# The case number is matched whole (a three-digit entry once also caught cases 1470 to 1479).
KNOWN_DIFFERENT = {
    '006', '147', '176',
    '096', '097', '162',  # group-left and group-right labels, changed by DDN 07ae76328
    '1804', '1806', '1807', '1808', '1810', '1812', '1814', '1816', '1818', '1822', '1824', '1826', '1828', '1830', '1832', '1834', '1836', '1838', '1840', '1842', '1844', '1846', '1848', '1850', '1852', '1856',  # the hand-drawn style, new in DDN 07ae76328
}
# DDN inserted the twelve extruded-chart cases 387 to 398 on 2026-12-13 and numbered every later case 12 higher; the numbers below follow the new numbering.
# The matrices, maps, timelines, panels, canvases and record tables of 2026-12-11 to 13 are drawn (the grid, rendering-grid.md; docs/ALPHA400_FINDINGS.md, finding 119).
# Diagram types DDN added from 2026-12-12 are all drawn (the process and Agile modules proc_*.py, the gantt chart in data_surfaces.py), except the position of the note card
# The strategy map (cases 953 to 970, proc_smap.py) and the scenario board (971 to 988, proc_scen.py) added by DDN on 2026-12-17/18 (revision 3a70cc4ea) are drawn and all match.
# DDN revision 65903182d (2026-12-18/19) added four profiles (dd.diamond@1, ost.tree@1, impact.map@1, exp.record@1: cases 1000 to 1071) and re-measured two
# (burndown.chart@1, smap.map@1); all six are drawn and match (proc_dd, proc_ost, proc_impact, proc_exp, proc_burndown, proc_smap). A profile DDN adds that the host
# renderer does not draw yet is listed here, and the second test asks for its removal once it matches.
# DDN revision 0eca1bf39 (2026-12-22) carries two profiles the host renderer does not draw yet: sup.record@1 (cases 1624 to 1652) and val.plan@1 (1653 to 1676).
# Reported to the owner as needed rendering work (2026-12-23); the second test asks for their removal once they match.
# DDN revision 07ae76328 (2026-12-25 refresh) adds six more profiles the host renderer does not draw yet (prov.record@1, rbac.record@1, term.glossary@1, runlin.record@1,
# chebotko.conceptual@1, chebotko.logical@1: cases 1677 to 1803 and 1858 on) and a hand-drawn style (cases 1804 to 1856, every profile in hand mode), and changed the
# drawing of group-left and group-right labels (cases 096, 097, 162). All are rendering work the DDN client tools already do; reported to the owner as needed host
# renderer work. The first test lists them below by number and the second asks for each one's removal once it matches.
NOT_YET_DRAWN: set[str] = {'sup.record@1', 'val.plan@1', 'prov.record@1', 'rbac.record@1', 'term.glossary@1', 'runlin.record@1',
                           'chebotko.conceptual@1', 'chebotko.logical@1'}


def profile_of(name):
    found = re.search(r'"?([a-z]+\.[a-z]+@\d+)', open(CONFORMANCE / 'ddn' / (name + '.ddn')).read())
    return found.group(1) if found else ''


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
        failing = sorted(n for n, v in self.results.items()
                         if v != 'ok' and n.split('-')[0] not in KNOWN_DIFFERENT and profile_of(n) not in NOT_YET_DRAWN)
        self.assertEqual(failing, [])

    def test_a_profile_that_is_now_drawn_leaves_the_not_yet_drawn_list(self):
        by_profile = collections.defaultdict(list)
        for n, v in self.results.items():
            if profile_of(n) in NOT_YET_DRAWN:
                by_profile[profile_of(n)].append(v)
        drawn = sorted(p for p, verdicts in by_profile.items() if all(v == 'ok' for v in verdicts))
        self.assertEqual(drawn, [], 'remove these from NOT_YET_DRAWN')

    def test_a_known_finding_that_now_matches_leaves_the_list(self):
        fixed = sorted(n for n, v in self.results.items() if v == 'ok' and n.split('-')[0] in KNOWN_DIFFERENT)
        self.assertEqual(fixed, [], 'remove these from KNOWN_DIFFERENT')


if __name__ == '__main__':
    unittest.main()
