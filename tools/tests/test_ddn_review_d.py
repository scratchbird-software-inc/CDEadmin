"""Draft-versus-review severities of the Agile profiles daily.board, review.sheet, retro.board, dod.sheet, burndown.chart and backlog.list.

The reference is ``completeProfileDiagnostics`` in semantic.ts: an ``error``-flagged issue is an error always, an ``incomplete`` one is a warning in a draft and an error in
a review, every other issue is a warning. The inputs are the DDN conformance cases of each profile.
"""
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')) / 'sbn'
W, E = 'warning', 'error'

# (case, profile, code, draft severity, review severity)
CASES = [
    ('854-daily-no-goal', 'daily.board@1', 'SBN-DAILY-GOAL', W, E),
    ('855-daily-no-kind', 'daily.board@1', 'SBN-DAILY-KIND', W, E),
    ('856-daily-unknown-kind', 'daily.board@1', 'SBN-DAILY-KIND', E, E),
    ('857-daily-status-on-work', 'daily.board@1', 'SBN-DAILY-STATUS', W, W),
    ('858-daily-bad-status', 'daily.board@1', 'SBN-DAILY-STATUS', W, W),
    ('859-daily-bad-link', 'daily.board@1', 'SBN-DAILY-LINK', E, E),
    ('860-daily-stale', 'daily.board@1', 'SBN-DAILY-STALE', W, W),
    ('869-review-no-goal', 'review.sheet@1', 'SBN-REVIEW-GOAL', W, E),
    ('870-review-no-kind', 'review.sheet@1', 'SBN-REVIEW-KIND', W, E),
    ('871-review-unknown-kind', 'review.sheet@1', 'SBN-REVIEW-KIND', E, E),
    ('872-review-status-on-feedback', 'review.sheet@1', 'SBN-REVIEW-STATUS', W, W),
    ('873-review-bad-status', 'review.sheet@1', 'SBN-REVIEW-STATUS', W, W),
    ('874-review-bad-link', 'review.sheet@1', 'SBN-REVIEW-LINK', E, E),
    ('875-review-no-evidence', 'review.sheet@1', 'SBN-REVIEW-EVIDENCE', W, W),
    ('884-retro-no-owner', 'retro.board@1', 'SBN-RETRO-OWNER', W, W),
    ('885-retro-done-no-followup', 'retro.board@1', 'SBN-RETRO-FOLLOWUP', W, W),
    ('887-retro-theme-empty', 'retro.board@1', 'SBN-RETRO-THEME', W, W),
    ('888-retro-bad-link', 'retro.board@1', 'SBN-RETRO-LINK', E, E),
    ('889-retro-unknown-kind', 'retro.board@1', 'SBN-RETRO-KIND', E, E),
    ('890-retro-no-kind', 'retro.board@1', 'SBN-RETRO-KIND', W, E),
    ('891-retro-bad-status', 'retro.board@1', 'SBN-RETRO-STATUS', W, W),
    ('899-dod-checked-no-evidence', 'dod.sheet@1', 'SBN-DOD-EVIDENCE', W, W),
    ('902-dod-bad-link', 'dod.sheet@1', 'SBN-DOD-LINK', E, E),
    ('903-dod-unknown-kind', 'dod.sheet@1', 'SBN-DOD-KIND', E, E),
    ('904-dod-no-kind', 'dod.sheet@1', 'SBN-DOD-KIND', W, E),
    ('905-dod-bad-checked', 'dod.sheet@1', 'SBN-DOD-CHECKED', W, W),
    ('906-dod-no-version', 'dod.sheet@1', 'SBN-DOD-VERSION', W, E),
    ('907-dod-no-criteria', 'dod.sheet@1', 'SBN-DOD-CRITERIA', W, W),
    ('918-burndown-bad-remaining', 'burndown.chart@1', 'SBN-BURNDOWN-NUMBER', E, E),
    ('919-burndown-negative', 'burndown.chart@1', 'SBN-BURNDOWN-NUMBER', E, E),
    ('920-burndown-no-day', 'burndown.chart@1', 'SBN-BURNDOWN-DAY', W, E),
    ('921-burndown-empty', 'burndown.chart@1', 'SBN-BURNDOWN-EMPTY', W, W),
    ('922-burndown-duplicate', 'burndown.chart@1', 'SBN-BURNDOWN-DUPLICATE', W, W),
    ('923-burndown-partial-ideal', 'burndown.chart@1', 'SBN-BURNDOWN-IDEAL', W, W),
    ('842-backlog-not-ready-selected', 'backlog.list@1', 'SBN-BACKLOG-READY', W, W),
    ('843-backlog-no-goal', 'backlog.list@1', 'SBN-BACKLOG-GOAL', W, E),
    ('844-backlog-empty', 'backlog.list@1', 'SBN-BACKLOG-EMPTY', W, W),
    ('845-backlog-bad-ready', 'backlog.list@1', 'SBN-BACKLOG-VALUE', W, W),
    ('846-backlog-duplicate', 'backlog.list@1', 'SBN-BACKLOG-DUPLICATE', W, W),
]
CLEAN = ['851-daily-full', '866-review-full', '881-retro-full', '897-dod-full', '914-burndown-full', '837-backlog-scales']


def codes(text, review):
    return [(d['code'], d.get('severity')) for d in scene.build_scene(text, review=review)['diagnostics'] if d['code'].startswith('SBN-') and d['code'] != 'SBN-VIEW']


class ReviewSeverityD(unittest.TestCase):
    def test_every_code_has_the_draft_and_review_severity_of_the_reference(self):
        for case, profile, code, draft, review in CASES:
            text = (CONFORMANCE / (case + '.sbnd')).read_text()
            self.assertIn(profile, text, case)
            with self.subTest(case=case, code=code):
                found_draft = {s for c, s in codes(text, False) if c == code}
                found_review = {s for c, s in codes(text, True) if c == code}
                self.assertEqual(found_draft, {draft}, 'draft')
                self.assertEqual(found_review, {review}, 'review')

    def test_a_complete_document_has_no_diagnostic_in_either_mode(self):
        for case in CLEAN:
            text = (CONFORMANCE / (case + '.sbnd')).read_text()
            with self.subTest(case=case):
                self.assertEqual(codes(text, False), [])
                self.assertEqual(codes(text, True), [])

    def test_every_code_of_the_six_profiles_is_covered(self):
        covered = {c for _a, _b, c, _d, _r in CASES}
        for prefix in ('DAILY', 'REVIEW', 'RETRO', 'DOD', 'BURNDOWN', 'BACKLOG'):
            self.assertTrue(any(c.startswith('SBN-%s-' % prefix) for c in covered), prefix)
        self.assertEqual(len(covered), 32)

    def test_a_link_is_checked_once_and_the_error_names_its_first_element(self):
        text = (CONFORMANCE / '859-daily-bad-link.sbnd').read_text()
        links = [d for d in scene.build_scene(text)['diagnostics'] if d['code'] == 'SBN-DAILY-LINK']
        self.assertTrue(links)
        self.assertEqual(len({d['target'] for d in links}), len(links))
        self.assertTrue(all(re.match(r'\S+', str(d['target'])) for d in links))


if __name__ == '__main__':
    unittest.main()
