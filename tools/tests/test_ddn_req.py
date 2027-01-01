"""The service request record (``req.board@1``, cases 1514 to 1538) against the DDN reference scenes, the checks of ``REQ-RULES.md`` through ``proc_req.analyse`` and the
caption, the severities of a draft and of a review and the arithmetic of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_req as r, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

STAGES = 'received; information needed; fulfilled'


def req(key, **extra):
    return {'key': key, 'title': key, 'kind': 'request', 'owner': 'Ravi', 'stage': 'received', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def codes_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-REQ')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_request_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'req.board@1']
        self.assertEqual(len(names), 25)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_a_missing_record_name_is_a_warning_in_a_draft_and_an_error_in_a_review(self):
        self.assertIn(('SBN-REQ-BOARD', 'warning', 'view'), codes_of('1525-req-no-board'))
        self.assertIn(('SBN-REQ-BOARD', 'error', 'view'), codes_of('1525-req-no-board', review=True))

    def test_missing_stages_follow_the_same_rule_but_repeated_stages_are_always_errors(self):
        self.assertIn(('SBN-REQ-STAGES', 'warning', 'view'), codes_of('1524-req-stages-missing'))
        self.assertIn(('SBN-REQ-STAGES', 'error', 'view'), codes_of('1524-req-stages-missing', review=True))
        self.assertIn(('SBN-REQ-STAGES', 'error', 'view'), codes_of('1523-req-stages-repeat'))
        self.assertIn(('SBN-REQ-STAGES', 'error', 'view'), codes_of('1522-req-stages-one'))


class Lists(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(r.items_of(' a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(r.items_of(None), [])


class Checks(unittest.TestCase):
    def test_a_clean_record_has_no_diagnostics(self):
        res = r.analyse([req('a', needs='x; y', provided='X', id='R1'), req('b', stage='fulfilled', needs='x', provided='x', evidence='e')], 'Board', STAGES)
        self.assertEqual(res['issues'], [])
        self.assertEqual(res['counts'], [1, 0, 1])
        self.assertEqual([(x['provided'], x['stage_index']) for x in res['rows']], [(1, 0), (1, 2)])
        self.assertEqual(r.caption(res), '2 requests: received 1, fulfilled 1')

    def test_matching_is_case_and_edge_blind_and_extras_are_kept_in_order(self):
        res = r.analyse([req('a', needs='Start date; Desk', provided='start DATE ; Badge; Parking')], 'B', STAGES)
        self.assertEqual([n['provided'] for n in res['rows'][0]['needs']], [True, False])
        self.assertEqual(res['rows'][0]['extras'], ['Badge', 'Parking'])
        self.assertEqual(found(res), [('SBN-REQ-PROVIDED', 'warning', 'a'), ('SBN-REQ-PROVIDED', 'warning', 'a')])

    def test_record_and_stage_list_checks_and_their_marks(self):
        res = r.analyse([req('a')], '', '')
        self.assertEqual([(i['code'], i['severity'], bool(i.get('incomplete'))) for i in res['issues']],
                         [('SBN-REQ-BOARD', 'warning', True), ('SBN-REQ-STAGES', 'warning', True)])
        self.assertEqual([(i['severity'], bool(i.get('incomplete'))) for i in r.analyse([], 'B', 'a; A')['issues'] if i['code'] == 'SBN-REQ-STAGES'], [('error', False)])
        self.assertEqual([(i['severity'], bool(i.get('incomplete'))) for i in r.analyse([], 'B', 'a; b; B')['issues'] if i['code'] == 'SBN-REQ-STAGES'], [('error', False)])

    def test_kind_and_stage_values(self):
        res = r.analyse([req('a', kind='ticket'), req('b', kind=None), req('c', stage=''), req('d', stage='Done')], 'B', STAGES)
        self.assertEqual(found(res), [('SBN-REQ-KIND', 'error', 'a'), ('SBN-REQ-STAGE', 'error', 'd'), ('SBN-REQ-STAGE', 'warning', 'c')])
        self.assertEqual(res['counts'], [2, 0, 0])
        self.assertEqual(r.caption(res), '4 requests: received 2')

    def test_the_last_stage_wants_all_information_and_evidence(self):
        res = r.analyse([req('a', stage='Fulfilled', needs='x; y', provided='x')], 'B', STAGES)
        self.assertEqual([i['message'] for i in res['issues']], ['Fulfilled with information outstanding', 'Fulfilled without evidence'])

    def test_owner_duplicate_ids_and_empty(self):
        res = r.analyse([req('a', owner='', id='R-1'), req('b', id=' r-1 ')], 'B', STAGES)
        self.assertEqual(found(res), [('SBN-REQ-DUPLICATE', 'warning', 'b'), ('SBN-REQ-OWNER', 'warning', 'a')])
        self.assertEqual(found(r.analyse([], 'B', STAGES)), [('SBN-REQ-EMPTY', 'warning', None)])

    def test_caption_singular_and_no_stages(self):
        self.assertEqual(r.caption(r.analyse([req('a')], 'B', STAGES)), '1 request: received 1')
        self.assertEqual(r.caption(r.analyse([req('a', stage='')], 'B', '')), '1 request')


class Drawing(unittest.TestCase):
    TEXT = ('version sbnd_v1.00\n\nelement "r" as "object"\n    with\n        id "r"\n        title "Laptop"\n        metadata\n            x_req\n'
            '                needs "A; B"\n                provided "A"\n                stage "received"\n\nview "v" as "req.board@1"\n    with\n        id "v"\n'
            '        projection\n            options\n                req_board "Desk"\n                req_stages "received; done"\n')

    def test_the_arithmetic_of_a_row_and_the_caption(self):
        items = scene.build_scene(self.TEXT)['items']
        row = next(i for i in items if i['target'] == 'r')
        # the band: 8 + 20 (name) + 4 + 25 (chips: 10 + one line of 15) + 8 = 65 high; the table starts 16 below it; the head row is 28 high
        self.assertEqual(row['bounds']['y'], 64 + 65 + 16 + 28)
        self.assertEqual(row['bounds']['height'], 12 + 2 * 15 + 4 + 14)           # two information lines, the tally in small type
        caption = next(i for i in items if i['target'] == 'v' and i['bounds']['height'] == 28 and i['bounds']['y'] > row['bounds']['y'])
        self.assertEqual(caption['primitives'][1]['runs'][0]['text'], '1 request: received 1')

    def test_a_provided_item_has_a_filled_box_and_a_tick_with_no_outline(self):
        row = next(i for i in scene.build_scene(self.TEXT)['items'] if i['target'] == 'r')
        ticks = [p for p in row['primitives'] if p['kind'] == 'path' and p['paint']['stroke'] == 'none']
        self.assertEqual(len(ticks), 1)
        self.assertEqual((ticks[0]['paint']['fill'], ticks[0]['paint']['stroke-width']), ('#ffffff', 0))


if __name__ == '__main__':
    unittest.main()
