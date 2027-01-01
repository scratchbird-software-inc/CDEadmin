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

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')) / 'sbn'
W, E = 'warning', 'error'
# case -> {code: (draft severity, review severity)}
CASES = {
    '694-sipoc-steps-two': {'SBN-SIPOC-STEPS': (W, W)},
    '695-sipoc-steps-nine': {'SBN-SIPOC-STEPS': (W, W)},
    '696-sipoc-empty-column': {'SBN-SIPOC-EMPTY': (W, W)},
    '700-sipoc-link-far': {'SBN-SIPOC-LINK': (W, W)},
    '701-sipoc-duplicate-column': {'SBN-SIPOC-COLUMN': (E, E)},
    '704-sipoc-no-column': {'SBN-SIPOC-COLUMN': (W, E)},
    '712-pdca-target-only': {'SBN-PDCA-MEASURE': (W, W)},
    '713-pdca-error-number': {'SBN-PDCA-NUMBER': (E, E)},
    '714-pdca-empty-stage': {'SBN-PDCA-EMPTY': (W, W)},
    '715-pdca-no-stage': {'SBN-PDCA-STAGE': (W, E), 'SBN-PDCA-EMPTY': (W, W)},
    '716-pdca-duplicate-stage': {'SBN-PDCA-STAGE': (E, E)},
    '717-pdca-unplaced': {'SBN-PDCA-STAGE': (W, E)},
    '719-pdca-decision-unknown': {'SBN-PDCA-DECISION': (W, W)},
    '742-eightd-cause-warning': {'SBN-8D-CAUSE': (W, W)},
    '743-eightd-validation': {'SBN-8D-VALIDATION': (W, W)},
    '744-eightd-order': {'SBN-8D-ORDER': (W, W)},
    '745-eightd-no-member': {'SBN-8D-MEMBER': (W, W)},
    '746-eightd-empty-active': {'SBN-8D-EMPTY': (W, W)},
    '747-eightd-no-discipline': {'SBN-8D-DISCIPLINE': (W, E)},
    '748-eightd-duplicate': {'SBN-8D-DISCIPLINE': (E, E)},
    '749-eightd-unknown': {'SBN-8D-DISCIPLINE': (E, E)},
    '750-eightd-unplaced': {'SBN-8D-DISCIPLINE': (W, E)},
    '775-a3-target-warning': {'SBN-A3-TARGET': (W, W)},
    '776-a3-analysis-warning': {'SBN-A3-ANALYSIS': (W, W), 'SBN-A3-EMPTY': (W, W)},
    '777-a3-owner-warning': {'SBN-A3-OWNER': (W, W)},
    '778-a3-date-error': {'SBN-A3-DATE': (E, E)},
    '779-a3-number-error': {'SBN-A3-NUMBER': (E, E), 'SBN-A3-TARGET': (W, W)},
    '780-a3-no-section': {'SBN-A3-SECTION': (W, E), 'SBN-A3-EMPTY': (W, W)},
    '781-a3-duplicate': {'SBN-A3-SECTION': (E, E)},
    '782-a3-unknown': {'SBN-A3-SECTION': (E, E)},
    '783-a3-unplaced': {'SBN-A3-SECTION': (W, E)},
    '784-a3-empty': {'SBN-A3-EMPTY': (W, W)},
}


def severities(text, review):
    out = {}
    for d in scene.build_scene(text, review=review)['diagnostics']:
        if d['code'].startswith('SBN-'):
            out.setdefault(d['code'], set()).add(d['severity'])
    return out


class ReviewSeverityTest(unittest.TestCase):
    def test_cases(self):
        for name, expected in CASES.items():
            text = (CONFORMANCE / (name + '.sbnd')).read_text()
            for review in (False, True):
                got = severities(text, review)
                self.assertEqual(set(got), set(expected), name)
                for code, pair in expected.items():
                    self.assertEqual(got[code], {pair[1 if review else 0]}, '%s %s %s' % (name, code, 'review' if review else 'draft'))

    def test_clean_cases_have_no_issue(self):
        for name in ('693-sipoc-full', '707-pdca-full', '738-eightd-full', '770-a3-full'):
            text = (CONFORMANCE / (name + '.sbnd')).read_text()
            for review in (False, True):
                self.assertEqual(severities(text, review), {}, name)

    def test_edited_cases(self):
        def edit(name, old, new):
            text = (CONFORMANCE / (name + '.sbnd')).read_text()
            self.assertIn(old, text)
            return text.replace(old, new, 1)
        # a column name that is not one is always an error (not marked incomplete)
        text = edit('696-sipoc-empty-column', 'column "supplier"', 'column "vendor"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['SBN-SIPOC-COLUMN'], {E})
        # a stage name that is not one is always an error
        text = edit('714-pdca-empty-stage', 'stage "plan"', 'stage "study"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['SBN-PDCA-STAGE'], {E})
        # a link that joins an entry in no column is a warning in both
        text = edit('700-sipoc-link-far', 'column "supplier"', 'column "vendor"')
        for review in (False, True):
            self.assertEqual(severities(text, review)['SBN-SIPOC-LINK'], {W})


if __name__ == '__main__':
    unittest.main()
