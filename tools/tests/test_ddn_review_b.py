"""Draft-versus-review severities of the process profiles sipoc.table@1, pdca.cycle@1, eightd.report@1 and a3.sheet@1.

The reference is ``completeProfileDiagnostics`` in profiles/src/semantic.ts: a missing name or placing is a warning in a draft and an error in a review ("incomplete");
a wrong value is an error either way; everything else is a warning either way. The inputs are the DDN conformance cases of each profile (and a few edits of them).
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')) / 'ddn'
W, E = 'warning', 'error'
# case -> {code: (draft severity, review severity)}
CASES = {
    '694-sipoc-steps-two': {'DDN-SIPOC-STEPS': (W, W)},
    '695-sipoc-steps-nine': {'DDN-SIPOC-STEPS': (W, W)},
    '696-sipoc-empty-column': {'DDN-SIPOC-EMPTY': (W, W)},
    '700-sipoc-link-far': {'DDN-SIPOC-LINK': (W, W)},
    '701-sipoc-duplicate-column': {'DDN-SIPOC-COLUMN': (E, E)},
    '704-sipoc-no-column': {'DDN-SIPOC-COLUMN': (W, E)},
    '712-pdca-target-only': {'DDN-PDCA-MEASURE': (W, W)},
    '713-pdca-error-number': {'DDN-PDCA-NUMBER': (E, E)},
    '714-pdca-empty-stage': {'DDN-PDCA-EMPTY': (W, W)},
    '715-pdca-no-stage': {'DDN-PDCA-STAGE': (W, E), 'DDN-PDCA-EMPTY': (W, W)},
    '716-pdca-duplicate-stage': {'DDN-PDCA-STAGE': (E, E)},
    '717-pdca-unplaced': {'DDN-PDCA-STAGE': (W, E)},
    '719-pdca-decision-unknown': {'DDN-PDCA-DECISION': (W, W)},
    '742-eightd-cause-warning': {'DDN-8D-CAUSE': (W, W)},
    '743-eightd-validation': {'DDN-8D-VALIDATION': (W, W)},
    '744-eightd-order': {'DDN-8D-ORDER': (W, W)},
    '745-eightd-no-member': {'DDN-8D-MEMBER': (W, W)},
    '746-eightd-empty-active': {'DDN-8D-EMPTY': (W, W)},
    '747-eightd-no-discipline': {'DDN-8D-DISCIPLINE': (W, E)},
    '748-eightd-duplicate': {'DDN-8D-DISCIPLINE': (E, E)},
    '749-eightd-unknown': {'DDN-8D-DISCIPLINE': (E, E)},
    '750-eightd-unplaced': {'DDN-8D-DISCIPLINE': (W, E)},
    '775-a3-target-warning': {'DDN-A3-TARGET': (W, W)},
    '776-a3-analysis-warning': {'DDN-A3-ANALYSIS': (W, W), 'DDN-A3-EMPTY': (W, W)},
    '777-a3-owner-warning': {'DDN-A3-OWNER': (W, W)},
    '778-a3-date-error': {'DDN-A3-DATE': (E, E)},
    '779-a3-number-error': {'DDN-A3-NUMBER': (E, E), 'DDN-A3-TARGET': (W, W)},
    '780-a3-no-section': {'DDN-A3-SECTION': (W, E), 'DDN-A3-EMPTY': (W, W)},
    '781-a3-duplicate': {'DDN-A3-SECTION': (E, E)},
    '782-a3-unknown': {'DDN-A3-SECTION': (E, E)},
    '783-a3-unplaced': {'DDN-A3-SECTION': (W, E)},
    '784-a3-empty': {'DDN-A3-EMPTY': (W, W)},
}


def severities(text, review):
    out = {}
    for d in scene.build_scene(text, review=review)['diagnostics']:
        if d['code'].startswith('DDN-'):
            out.setdefault(d['code'], set()).add(d['severity'])
    return out


class ReviewSeverityTest(unittest.TestCase):
    def test_cases(self):
        for name, expected in CASES.items():
            text = (CONFORMANCE / (name + '.ddn')).read_text()
            for review in (False, True):
                got = severities(text, review)
                self.assertEqual(set(got), set(expected), name)
                for code, pair in expected.items():
                    self.assertEqual(got[code], {pair[1 if review else 0]}, '%s %s %s' % (name, code, 'review' if review else 'draft'))

    def test_clean_cases_have_no_issue(self):
        for name in ('693-sipoc-full', '707-pdca-full', '738-eightd-full', '770-a3-full'):
            text = (CONFORMANCE / (name + '.ddn')).read_text()
            for review in (False, True):
                self.assertEqual(severities(text, review), {}, name)

    def test_edited_cases(self):
        def edit(name, old, new):
            text = (CONFORMANCE / (name + '.ddn')).read_text()
            self.assertIn(old, text)
            return text.replace(old, new, 1)
        # a column name that is not one is always an error (not marked incomplete)
        text = edit('696-sipoc-empty-column', 'column "supplier"', 'column "vendor"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['DDN-SIPOC-COLUMN'], {E})
        # a stage name that is not one is always an error
        text = edit('714-pdca-empty-stage', 'stage "plan"', 'stage "study"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['DDN-PDCA-STAGE'], {E})
        # a link that joins an entry in no column is a warning in both
        text = edit('700-sipoc-link-far', 'column "supplier"', 'column "vendor"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['DDN-SIPOC-LINK'], {W})


if __name__ == '__main__':
    unittest.main()
