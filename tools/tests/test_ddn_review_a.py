"""Draft and review severities of lineage.dataset@1, incident.timeline@1 and resource.load@1 (semantic.ts completeProfileDiagnostics).

The inputs are the DDN conformance cases of each profile, sometimes with one line changed to reach a code. A mark of 'incomplete' is a warning in a draft and an error in a
review; an unmarked wrong value is an error in both; a plain warning stays a warning.
"""
import glob
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')) / 'sbn'


def case(number, *edits):
    found = glob.glob(str(CONFORMANCE / ('%d-*.sbnd' % number)))
    if not found:
        raise unittest.SkipTest('conformance case %d is not available' % number)
    text = open(found[0]).read()
    for old, new in edits:
        assert old in text, old
        text = text.replace(old, new, 1)
    return text


def severities(text, code):
    """(draft, review) severities of every diagnostic with the code, in order."""
    draft = [d['severity'] for d in scene.build_scene(text)['diagnostics'] if d['code'] == code]
    review = [d['severity'] for d in scene.build_scene(text, review=True)['diagnostics'] if d['code'] == code]
    return draft, review


class Reviewed(unittest.TestCase):
    def check(self, text, code, draft, review, count=1):
        got = severities(text, code)
        self.assertEqual(got, ([draft] * count, [review] * count), code)


class LoadTests(Reviewed):
    def test_missing_resource_is_incomplete(self):
        self.check(case(659), 'SBN-LOAD-DATES', 'warning', 'error')

    def test_missing_capacity_is_incomplete(self):
        self.check(case(660), 'SBN-LOAD-DATES', 'warning', 'error')

    def test_wrong_capacity_is_an_error(self):
        self.check(case(652, ('capacity 40', 'capacity "lots"')), 'SBN-LOAD-DATES', 'error', 'error')

    def test_missing_amount_is_incomplete(self):
        self.check(case(652, ('                amount 30\n', '')), 'SBN-LOAD-DATES', 'warning', 'error')

    def test_missing_date_is_incomplete(self):
        self.check(case(652, ('                from "2026-03-09"\n', '')), 'SBN-LOAD-DATES', 'warning', 'error')

    def test_unreal_date_is_an_error(self):
        self.check(case(655), 'SBN-LOAD-DATES', 'error', 'error')

    def test_bad_bucket_is_an_error(self):
        self.check(case(652, ('            options\n', '            options\n                bucket "year"\n')), 'SBN-LOAD-DATES', 'error', 'error')

    def test_over_capacity_is_a_warning(self):
        self.check(case(652), 'SBN-LOAD-OVER', 'warning', 'warning')

    def test_clipped_is_a_warning(self):
        self.check(case(654), 'SBN-LOAD-RANGE', 'warning', 'warning', 2)


class LineageTests(Reviewed):
    def test_missing_confidence_is_incomplete(self):
        self.check(case(672), 'SBN-LINEAGE-CONFIDENCE', 'warning', 'error')

    def test_wrong_confidence_is_an_error(self):
        self.check(case(666, ('confidence "observed"', 'confidence "certain"')), 'SBN-LINEAGE-CONFIDENCE', 'error', 'error')

    def test_cycle_is_an_error(self):
        self.check(case(673), 'SBN-LINEAGE-CYCLE', 'error', 'error')

    def test_unreal_day_is_an_error(self):
        self.check(case(674), 'SBN-LINEAGE-DATE', 'error', 'error')

    def test_orphan_is_a_warning(self):
        self.check(case(675), 'SBN-LINEAGE-ORPHAN', 'warning', 'warning')


class IncidentTests(Reviewed):
    def test_missing_time_is_incomplete(self):
        self.check(case(680, ('                time "2026-03-03T10:05"\n', '')), 'SBN-INCIDENT-TIME', 'warning', 'error')

    def test_unreadable_time_is_an_error(self):
        self.check(case(685), 'SBN-INCIDENT-TIME', 'error', 'error')

    def test_missing_and_unknown_kind_are_incomplete(self):
        self.check(case(687), 'SBN-INCIDENT-KIND', 'warning', 'error', 2)

    def test_missing_state_is_a_warning(self):
        self.check(case(680, ('                state "open"\n', '')), 'SBN-INCIDENT-STATE', 'warning', 'warning')

    def test_wrong_state_is_a_warning(self):
        self.check(case(680, ('state "open"', 'state "stuck"')), 'SBN-INCIDENT-STATE', 'warning', 'warning')

    def test_resolved_before_detected_is_a_warning(self):
        self.check(case(684), 'SBN-INCIDENT-ORDER', 'warning', 'warning')

    def test_no_detected_entry_is_a_warning(self):
        self.check(case(680, ('kind "detected"', 'kind "update"')), 'SBN-INCIDENT-NOBEGIN', 'warning', 'warning')


if __name__ == '__main__':
    unittest.main()
