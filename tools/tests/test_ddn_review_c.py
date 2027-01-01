"""Draft-versus-review severity of the diagnostics of force.field@1, whys.tree@1, irel.diagram@1 and pdpc.chart@1.

The mapping is ``completeProfileDiagnostics`` in the DDN reference (packages/profiles/src/semantic.ts) with the ``incomplete`` marks of force.ts, whys.ts, irel.ts and
pdpc.ts. The inputs are the reference's conformance cases; each row is (case, code, severity in a draft, severity in a review)."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402

CASES = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')) / 'sbn'
E, W = 'error', 'warning'
# (case, code, draft, review): E/E is a wrong value (always an error), W/E an `incomplete` mark, W/W a plain warning.
ROWS = [
    ('797-force-no-change', 'SBN-FORCE-CHANGE', W, E),
    ('798-force-no-side', 'SBN-FORCE-SIDE', W, E),            # a container with no side name: incomplete
    ('801-force-unplaced', 'SBN-FORCE-SIDE', W, E),           # a force on no side: incomplete
    ('799-force-duplicate-side', 'SBN-FORCE-SIDE', E, E),
    ('800-force-unknown-side', 'SBN-FORCE-SIDE', E, E),
    ('795-force-score-six', 'SBN-FORCE-SCORE', E, E),
    ('796-force-score-decimal', 'SBN-FORCE-SCORE', E, E),
    ('792-force-mixed', 'SBN-FORCE-MIXED', W, W),
    ('794-force-no-evidence', 'SBN-FORCE-EVIDENCE', W, W),
    ('802-force-empty', 'SBN-FORCE-EMPTY', W, W),
    ('764-whys-no-parent', 'SBN-WHYS-PARENT', W, E),
    ('763-whys-two-parents', 'SBN-WHYS-PARENT', E, E),
    ('765-whys-no-problem', 'SBN-WHYS-PROBLEM', W, E),
    ('761-whys-two-problems', 'SBN-WHYS-PROBLEM', E, E),
    ('762-whys-cycle', 'SBN-WHYS-CYCLE', E, E),
    ('759-whys-no-evidence', 'SBN-WHYS-EVIDENCE', W, W),
    ('760-whys-action-warning', 'SBN-WHYS-ACTION', W, W),
    ('766-whys-status-warning', 'SBN-WHYS-STATUS', W, W),
    ('813-irel-self', 'SBN-IREL-SELF', E, E),
    ('814-irel-duplicate', 'SBN-IREL-DUPLICATE', W, W),
    ('812-irel-orphan', 'SBN-IREL-ORPHAN', W, W),
    ('816-irel-one', 'SBN-IREL-SMALL', W, W),
    ('815-irel-thirteen', 'SBN-IREL-LARGE', W, W),
    ('829-pdpc-no-objective', 'SBN-PDPC-OBJECTIVE', W, E),
    ('828-pdpc-two-objectives', 'SBN-PDPC-OBJECTIVE', E, E),
    ('826-pdpc-two-parents', 'SBN-PDPC-PARENT', E, E),
    ('825-pdpc-straight', 'SBN-PDPC-PARENT', E, E),
    ('827-pdpc-cycle', 'SBN-PDPC-CYCLE', E, E),
    ('824-pdpc-uncovered', 'SBN-PDPC-UNCOVERED', W, W),
    ('830-pdpc-feasible-warning', 'SBN-PDPC-FEASIBLE', W, W),
    ('831-pdpc-orphan', 'SBN-PDPC-ORPHAN', W, W),            # a node with no parent is only a warning, even in a review
]
CLEAN = ['754-whys-chain', '789-force-full', '807-irel-five', '821-pdpc-three-steps']


def severities(name, review):
    found = scene.build_scene((CASES / (name + '.sbnd')).read_text(), review=review)['diagnostics']
    out = {}
    for d in found:
        if d['code'].startswith('SBN-'):
            out.setdefault(d['code'], set()).add(d['severity'])
    return out


@unittest.skipUnless(CASES.is_dir(), 'DDN conformance cases not available')
class ReviewSeverityC(unittest.TestCase):
    def test_every_rule(self):
        for name, code, draft, review in ROWS:
            with self.subTest(case=name, code=code):
                self.assertEqual(severities(name, False).get(code), {draft})
                self.assertEqual(severities(name, True).get(code), {review})

    def test_clean_cases_have_no_diagnostics(self):
        for name in CLEAN:
            with self.subTest(case=name):
                self.assertEqual(severities(name, False), {})
                self.assertEqual(severities(name, True), {})

    def test_incomplete_mark_only_where_missing(self):
        text = (CASES / '764-whys-no-parent.sbnd').read_text()
        marked = [d for d in scene.build_scene(text)['diagnostics'] if d.get('code') == 'SBN-WHYS-PARENT']
        self.assertTrue(marked and all(d.get('incomplete') for d in marked))
        text = (CASES / '763-whys-two-parents.sbnd').read_text()
        wrong = [d for d in scene.build_scene(text)['diagnostics'] if d.get('code') == 'SBN-WHYS-PARENT']
        self.assertTrue(wrong and not any(d.get('incomplete') for d in wrong))


if __name__ == '__main__':
    unittest.main()
