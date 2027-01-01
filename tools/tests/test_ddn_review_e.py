"""Draft versus review severities of the diagnostics of the group E profiles (okr.tree, scen.board, dd.diamond, ost.tree, impact.map, exp.record, dmaic.project,
kanban.board, flow.metrics, smap.map) against ``completeProfileDiagnostics(view, records, review)`` of the DDN reference (``semantic.ts``).

A diagnostic the reference marks ``incomplete`` is a warning in a draft and an error in a review; one it marks ``error`` is an error always; the rest are warnings
always (``scene.apply_review``). Each case below is a conformance document; the expectation is the exact set of (code, severity) of the profile's diagnostics.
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

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))

# case -> ((code, draft, review), ...). Missing = something only absent (incomplete); the rest is an error or a warning whatever the status.
CASES = {
    # okr.tree@1
    '949-okr-no-kind': (('OKR-KIND', 'warning', 'error'),),
    '947-okr-no-period': (('OKR-PERIOD', 'warning', 'error'),),
    '948-okr-unknown-kind': (('OKR-KIND', 'error', 'error'),),
    '939-okr-target-equals-start': (('OKR-TARGET', 'error', 'error'),),
    '940-okr-bad-number': (('OKR-NUMBER', 'error', 'error'),),
    '942-okr-result-under-result': (('OKR-PARENT', 'error', 'error'),),
    '943-okr-two-parents': (('OKR-PARENT', 'error', 'error'),),
    '944-okr-cycle': (('OKR-PARENT', 'error', 'error'), ('OKR-CYCLE', 'error', 'error')),
    '937-okr-no-numbers': (('OKR-MEASURE', 'warning', 'warning'),),
    '945-okr-no-owner': (('OKR-OWNER', 'warning', 'warning'),),
    '946-okr-orphan': (('OKR-ORPHAN', 'warning', 'warning'),),
    # scen.board@1
    '982-scen-no-kind': (('SCEN-KIND', 'warning', 'error'),),
    '977-scen-no-baseline': (('SCEN-BASELINE', 'warning', 'error'),),
    '978-scen-two-baselines': (('SCEN-BASELINE', 'warning', 'error'), ('SCEN-CHANGE', 'warning', 'warning')),
    '981-scen-unknown-kind': (('SCEN-KIND', 'error', 'error'),),
    '979-scen-outside': (('SCEN-PARENT', 'error', 'error'),),
    '980-scen-nested': (('SCEN-PARENT', 'error', 'error'),),
    '976-scen-not-number': (('SCEN-NUMBER', 'error', 'error'), ('SCEN-CHANGE', 'warning', 'warning')),
    '975-scen-unit-differs': (('SCEN-UNIT', 'warning', 'warning'), ('SCEN-CHANGE', 'warning', 'warning')),
    '983-scen-duplicate': (('SCEN-DUPLICATE', 'warning', 'warning'),),
    '984-scen-no-narrative': (('SCEN-NARRATIVE', 'warning', 'warning'),),
    '985-scen-no-change': (('SCEN-CHANGE', 'warning', 'warning'),),
    # dd.diamond@1
    '1005-dd-no-kind': (('DD-KIND', 'warning', 'error'),),
    '999-dd-no-why': (('DD-WHY', 'warning', 'error'),),
    '1004-dd-unknown-kind': (('DD-KIND', 'error', 'error'),),
    '995-dd-phase-twice': (('DD-PHASE', 'error', 'error'),),
    '996-dd-unknown-phase': (('DD-PHASE', 'error', 'error'),),
    '997-dd-outside': (('DD-PHASE', 'error', 'error'),),
    '1000-dd-self': (('DD-SELF', 'error', 'error'),),
    '1001-dd-duplicate': (('DD-DUPLICATE', 'warning', 'warning'),),
    '1002-dd-no-evidence': (('DD-EVIDENCE', 'warning', 'warning'),),
    '1003-dd-orphan': (('DD-ORPHAN', 'warning', 'warning'),),
    # ost.tree@1
    '1024-ost-unknown-kind': (('OST-KIND', 'error', 'error'), ('OST-KIND', 'warning', 'error')),
    '1018-ost-no-outcome': (('OST-OUTCOME', 'warning', 'error'), ('OST-ORPHAN', 'warning', 'warning')),
    '1019-ost-two-outcomes': (('OST-OUTCOME', 'warning', 'error'),),
    '1020-ost-wrong-parent': (('OST-PARENT', 'error', 'error'),),
    '1021-ost-two-parents': (('OST-PARENT', 'error', 'error'),),
    '1022-ost-cycle': (('OST-PARENT', 'error', 'error'), ('OST-CYCLE', 'error', 'error')),
    '1023-ost-orphan': (('OST-ORPHAN', 'warning', 'warning'),),
    '1014-ost-customer-no-source': (('OST-SOURCE', 'warning', 'warning'),),
    '1015-ost-unknown-evidence': (('OST-EVIDENCE', 'warning', 'warning'),),
    '1016-ost-untested': (('OST-UNTESTED', 'warning', 'warning'),),
    '1017-ost-status-on-solution': (('OST-STATUS', 'warning', 'warning'),),
    # impact.map@1
    '1042-impact-unknown-kind': (('IMPACT-KIND', 'error', 'error'), ('IMPACT-KIND', 'warning', 'error')),
    '1035-impact-no-goal': (('IMPACT-ORPHAN', 'warning', 'warning'), ('IMPACT-GOAL', 'warning', 'error'), ('IMPACT-EMPTY', 'warning', 'warning')),
    '1036-impact-two-goals': (('IMPACT-GOAL', 'warning', 'error'), ('IMPACT-EMPTY', 'warning', 'warning')),
    '1038-impact-wrong-parent': (('IMPACT-PARENT', 'error', 'error'), ('IMPACT-EMPTY', 'warning', 'warning')),
    '1039-impact-two-parents': (('IMPACT-PARENT', 'error', 'error'),),
    '1040-impact-cycle': (('IMPACT-PARENT', 'error', 'error'), ('IMPACT-CYCLE', 'error', 'error'), ('IMPACT-EMPTY', 'warning', 'warning')),
    '1041-impact-orphan': (('IMPACT-ORPHAN', 'warning', 'warning'), ('IMPACT-EMPTY', 'warning', 'warning')),
    '1032-impact-shipped': (('IMPACT-EVIDENCE', 'warning', 'warning'),),
    '1033-impact-unknown-status': (('IMPACT-STATUS', 'warning', 'warning'),),
    '1043-impact-no-measure': (('IMPACT-MEASURE', 'warning', 'warning'), ('IMPACT-EMPTY', 'warning', 'warning')),
    # exp.record@1
    '1065-exp-unknown-kind': (('EXP-KIND', 'error', 'error'), ('EXP-KIND', 'warning', 'error'), ('EXP-EMPTY', 'warning', 'warning')),
    '1055-exp-bad-decision': (('EXP-DECISION', 'error', 'error'),),
    '1056-exp-decision-on-experiment': (('EXP-DECISION', 'warning', 'warning'),),
    '1061-exp-wrong-parent': (('EXP-PARENT', 'error', 'error'), ('EXP-EMPTY', 'warning', 'warning')),
    '1062-exp-two-parents': (('EXP-PARENT', 'error', 'error'), ('EXP-CRITERION', 'warning', 'warning')),
    '1063-exp-cycle': (('EXP-PARENT', 'error', 'error'), ('EXP-CYCLE', 'error', 'error'), ('EXP-CRITERION', 'warning', 'warning')),
    '1064-exp-orphan': (('EXP-ORPHAN', 'warning', 'warning'), ('EXP-EMPTY', 'warning', 'warning')),
    '1053-exp-no-observation': (('EXP-OBSERVATION', 'warning', 'warning'),),
    '1054-exp-no-reason': (('EXP-REASON', 'warning', 'warning'),),
    '1057-exp-no-criterion': (('EXP-CRITERION', 'warning', 'warning'),),
    '1058-exp-no-experiment': (('EXP-EMPTY', 'warning', 'warning'),),
    '1059-exp-status-on-hypothesis': (('EXP-STATUS', 'warning', 'warning'),),
    '1060-exp-unknown-status': (('EXP-STATUS', 'warning', 'warning'),),
    # dmaic.project@1
    '730-dmaic-no-phase': (('DMAIC-PHASE', 'warning', 'error'), ('DMAIC-EMPTY', 'warning', 'warning')),
    '734-dmaic-unplaced': (('DMAIC-PHASE', 'warning', 'error'),),
    '731-dmaic-duplicate-phase': (('DMAIC-PHASE', 'error', 'error'),),
    '728-dmaic-error-number': (('DMAIC-NUMBER', 'error', 'error'),),
    '729-dmaic-empty-phase': (('DMAIC-EMPTY', 'warning', 'warning'),),
    '725-dmaic-order': (('DMAIC-ORDER', 'warning', 'warning'),),
    '732-dmaic-no-evidence': (('DMAIC-EVIDENCE', 'warning', 'warning'),),
    # kanban.board@1
    '632-kanban-over-limit': (('KANBAN-WIP', 'warning', 'warning'),),
    '635-kanban-no-column': (('KANBAN-NOCOLUMN', 'warning', 'warning'),),
    # flow.metrics@1
    '647-flow-no-cutoff': (('FLOW-CUTOFF', 'warning', 'error'),),
    '645-flow-after-cutoff': (('FLOW-AFTERCUTOFF', 'warning', 'warning'),),
    '646-flow-error-no-start': (('FLOW-DATES', 'error', 'error'),),
    # smap.map@1
    '967-smap-no-kind': (('SMAP-KIND', 'warning', 'error'),),
    '958-smap-no-hypothesis': (('SMAP-HYPOTHESIS', 'warning', 'error'),),
    '957-smap-text': (('SMAP-HYPOTHESIS', 'warning', 'error'),),
    '965-smap-unknown-kind': (('SMAP-KIND', 'error', 'error'),),
    '959-smap-outside': (('SMAP-PERSPECTIVE', 'error', 'error'),),
    '966-smap-wrong-kind': (('SMAP-PERSPECTIVE', 'error', 'error'),),
    '960-smap-self': (('SMAP-SELF', 'error', 'error'),),
    '961-smap-duplicate': (('SMAP-DUPLICATE', 'warning', 'warning'),),
    '963-smap-empty': (('SMAP-EMPTY', 'warning', 'warning'),),
    '964-smap-orphan': (('SMAP-ORPHAN', 'warning', 'warning'),),
}

# Documents with no conformance case of their own: (base case, replacements, profile prefix, expected). Each replacement is (old, new).
EDITED = {
    'dmaic-unknown-phase': ('723-dmaic-full', (('phase "improve"', 'phase "bogus"'),), 'SBN-DMAIC', (('SBN-DMAIC-PHASE', 'error', 'error'), ('SBN-DMAIC-EMPTY', 'warning', 'warning'))),
    'dmaic-two-containers-one-phase': ('723-dmaic-full', (('phase "improve"', 'phase "measure"'),), 'SBN-DMAIC', (('SBN-DMAIC-PHASE', 'error', 'error'), ('SBN-DMAIC-EMPTY', 'warning', 'warning'))),
    'flow-bad-cutoff': ('639-flow-board', (('cutoff "2026-03-31"', 'cutoff "2026-13-45"'),), 'SBN-FLOW', (('SBN-FLOW-DATES', 'error', 'error'),)),
    'flow-window-after-cutoff': ('639-flow-board', (('cutoff "2026-03-31"', 'cutoff "2026-03-31"\n                window_start "2026-04-30"'),), 'SBN-FLOW',
                                 (('SBN-FLOW-DATES', 'error', 'error'),)),
    'flow-finish-before-start': ('639-flow-board', (('finished "2026-03-09"', 'finished "2026-03-01"'),), 'SBN-FLOW', (('SBN-FLOW-DATES', 'error', 'error'),)),
    'flow-date-not-text': ('639-flow-board', (('started "2026-03-04"', 'started 20260304'),), 'SBN-FLOW', (('SBN-FLOW-DATES', 'error', 'error'),)),
}

KANBAN_TWO_COLUMNS = '''version sbnd_v1.00

element "conf::c1" as "container"
    with
        id "conf::c1"
        title "Doing"
        members
            item
                id "conf::k1"

element "conf::c2" as "container"
    with
        id "conf::c2"
        title "Done"
        members
            item
                id "conf::k1"

element "conf::k1" as "object"
    with
        id "conf::k1"
        title "One"

view "view" as "kanban.board@1"
    with
        id "view"
        selection
            include
                item
                    id "conf::c1"
                item
                    id "conf::c2"
                item
                    id "conf::k1"
'''


def profile_diagnostics(text, review, prefix=''):
    found = scene.build_scene(text, review=review)['diagnostics']
    return {(d['code'][4:], d['severity']) for d in found if d.get('code', '').startswith('SBN-' + prefix) and d['code'] != 'view-frame-inferred' and d.get('severity')}


def source(name):
    return (CONFORMANCE / 'sbn' / (name + '.sbnd')).read_text()


@unittest.skipUnless((CONFORMANCE / 'sbn').is_dir(), 'DDN conformance set not available')
class ReviewSeverities(unittest.TestCase):
    def test_every_case_draft_and_review(self):
        for name, expected in sorted(CASES.items()):
            text = source(name)
            profile = re.search(r'"?([a-z]+\.[a-z]+)@\d+', text).group(1)
            prefix = {'okr.tree': 'OKR', 'scen.board': 'SCEN', 'dd.diamond': 'DD', 'ost.tree': 'OST', 'impact.map': 'IMPACT', 'exp.record': 'EXP', 'dmaic.project': 'DMAIC',
                      'kanban.board': 'KANBAN', 'flow.metrics': 'FLOW', 'smap.map': 'SMAP'}[profile]
            with self.subTest(case=name, status='draft'):
                self.assertEqual(profile_diagnostics(text, False, prefix + '-'), {(c, d) for c, d, _r in expected})
            with self.subTest(case=name, status='review'):
                self.assertEqual(profile_diagnostics(text, True, prefix + '-'), {(c, r) for c, _d, r in expected})

    def test_documents_edited_from_a_case(self):
        for label, (base, replacements, prefix, expected) in sorted(EDITED.items()):
            text = source(base)
            for old, new in replacements:
                self.assertIn(old, text, label)
                text = text.replace(old, new)
            for review, column in ((False, 1), (True, 2)):  # expected is (code, draft, review)
                with self.subTest(case=label, review=review):
                    self.assertEqual(profile_diagnostics(text, review, prefix[4:] + '-'), {(x[0][4:], x[column]) for x in expected})

    def test_a_card_in_two_columns_is_an_error_in_a_draft_and_in_a_review(self):
        for review in (False, True):
            self.assertIn(('KANBAN-COLUMN', 'error'), profile_diagnostics(KANBAN_TWO_COLUMNS, review, 'KANBAN-'))

    def test_marks_follow_the_reference(self):
        """The scene of a draft carries the mark on exactly the incomplete diagnostics; an error never carries one."""
        marked = {}
        for name in CASES:
            text = source(name)
            for d in scene.build_scene(text)['diagnostics']:
                if d.get('severity') == 'error':
                    self.assertFalse(d.get('incomplete'), (name, d['code']))
                if d.get('incomplete'):
                    marked.setdefault(d['code'], set()).add(name)
        self.assertEqual(sorted(marked), sorted({'SBN-OKR-KIND', 'SBN-OKR-PERIOD', 'SBN-SCEN-KIND', 'SBN-SCEN-BASELINE', 'SBN-DD-KIND', 'SBN-DD-WHY', 'SBN-OST-KIND', 'SBN-OST-OUTCOME',
                                                 'SBN-IMPACT-KIND', 'SBN-IMPACT-GOAL', 'SBN-EXP-KIND', 'SBN-DMAIC-PHASE', 'SBN-FLOW-CUTOFF', 'SBN-SMAP-KIND', 'SBN-SMAP-HYPOTHESIS'}))


if __name__ == '__main__':
    unittest.main()
