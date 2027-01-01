"""The Kano model record (``kano.model@1``, cases 1246 to 1270) against the DDN reference scenes (``rendering-kano.md``, ``profiles/src/kano.ts``,
``KANO-RULES.md``): the table, the categories, the counts, the checks through ``proc_kano.analyse`` and the arithmetic of a drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_kano, scene as scene_module  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

TABLE = 'like/dislike=one-dimensional, like/like=questionable, dislike/like=reverse, neutral/neutral=indifferent, like/neutral=attractive, expect/dislike=must-be'


def feature(key, members, **extra):
    return {'key': key, 'title': key, 'kind': None, 'note': None, 'members': members, **extra}


def response(key, f='like', d='dislike', **extra):
    return {'key': key, 'title': '', 'kind': None, 'functional': f, 'dysfunctional': d, 'who': None, 'note': None, 'members': [], **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_kano_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'kano.model@1']
        self.assertEqual(len(names), 25)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class TheTable(unittest.TestCase):
    def test_cells_bad_parts_and_repeats(self):
        t = proc_kano.parse_table('like/dislike=one-dimensional, like/dislike=one-dimensional, like/dislike=must-be, nonsense, like/Like=attractive, , a/b=c')
        self.assertEqual(t['cells'], {'like/dislike': 'one-dimensional'})
        self.assertEqual(t['repeated'], ['like/dislike=must-be'])
        self.assertEqual(t['bad'], ['nonsense', 'like/Like=attractive', 'a/b=c'])
        self.assertTrue(t['written'])
        self.assertFalse(proc_kano.parse_table('  ')['written'])

    def test_caption(self):
        self.assertEqual(proc_kano.caption(1, 1), '1 feature, 1 response')
        self.assertEqual(proc_kano.caption(4, 55), '4 features, 55 responses')


class TheChecks(unittest.TestCase):
    def test_counts_and_most_common(self):
        r = proc_kano.analyse([feature('f', ['a', 'b', 'c']), feature('g', ['x']), feature('h', [])],
                              [response('a'), response('b'), response('c', 'neutral', 'neutral'), response('x', 'like', 'like')], TABLE)
        f, g, h = r['features']
        self.assertEqual(f['counts'], [0, 2, 0, 1, 0, 0])
        self.assertEqual(f['most'], 'most common: one-dimensional')
        self.assertEqual(g['most'], 'most common: questionable')
        self.assertEqual(h['most'], 'no responses')
        self.assertIn(('SBN-KANO-EMPTY', 'warning', 'h'), found(r))
        self.assertEqual(r['issues'][0:0], [])

    def test_a_tie_and_no_category(self):
        r = proc_kano.analyse([feature('f', ['a', 'b']), feature('g', ['c'])], [response('a'), response('b', 'like', 'neutral'), response('c', 'expect', 'tolerate')], TABLE)
        self.assertEqual(r['features'][0]['most'], 'most common: tie')
        self.assertEqual(r['features'][1]['most'], 'most common: none')
        self.assertIn(('SBN-KANO-CELL', 'error', 'c'), found(r))

    def test_table_and_answer_diagnostics(self):
        self.assertEqual(found(proc_kano.analyse([feature('f', ['a'])], [response('a', None, 'like')], None)),
                         [('SBN-KANO-ANSWER', 'error', 'a'), ('SBN-KANO-TABLE', 'warning', 'view')])
        r = proc_kano.analyse([], [], 'bad, like/like=attractive, like/like=must-be')
        self.assertEqual(found(r), [('SBN-KANO-EMPTY', 'warning', 'view'), ('SBN-KANO-TABLE', 'error', 'view'), ('SBN-KANO-TABLE', 'error', 'view')])

    def test_kinds_outside_nesting_and_duplicates(self):
        r = proc_kano.analyse([feature('f', ['a', 'g'], title='Same'), feature('g', [], title=' same ', kind='thing')],
                              [response('a'), response('x'), response('y', kind='question', title='Q')], TABLE)
        codes = found(r)
        self.assertIn(('SBN-KANO-OUTSIDE', 'error', 'g'), codes)
        self.assertIn(('SBN-KANO-OUTSIDE', 'error', 'x'), codes)
        self.assertIn(('SBN-KANO-KIND', 'error', 'g'), codes)
        self.assertIn(('SBN-KANO-KIND', 'error', 'y'), codes)
        self.assertIn(('SBN-KANO-DUPLICATE', 'warning', 'g'), codes)
        self.assertEqual([o['kind'] for o in r['other']], ['question'])
        self.assertEqual(len(r['outside']), 1)
        self.assertEqual(r['features'][1]['bad_kind'], 'thing')


class BuiltThroughTheScene(unittest.TestCase):
    @staticmethod
    def text(table=None):
        out = ['version sbnd_v1.00\n',
               'element "f" as "container"\n    with\n        id "f"\n        title "Offline"\n        members\n            item\n                id "r1"\n',
               'element "r1" as "object"\n    with\n        id "r1"\n        metadata\n            x_kano\n                functional "like"\n                dysfunctional "dislike"\n',
               'view "v" as "kano.model@1"\n    with\n        id "v"\n        title "T"\n' + ('        projection\n            options\n                kano_table "%s"\n' % table if table else '')]
        return '\n'.join(out)

    @staticmethod
    def words(s):
        return [r['text'] for i in s['items'] for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]

    def test_a_record_draws_the_table_key_panel_and_caption(self):
        s = scene_module.build_scene(self.text('like/dislike=one-dimensional'))
        w = self.words(s)
        for word in ('Classification table', 'Dysfunctional', 'one-dimensional', 'Bar colours, in this order:', 'Offline', '1 response', 'most common: one-dimensional', '1 feature, 1 response'):
            self.assertIn(word, w)
        self.assertNotIn('SBN-PROFILE-NOT-DRAWN', [d['code'] for d in s['diagnostics']])

    def test_no_table_is_written_and_warned(self):
        s = scene_module.build_scene(self.text())
        self.assertTrue(any(w.startswith('No kano_table is written') for w in self.words(s)))
        self.assertIn('SBN-KANO-TABLE', [d['code'] for d in s['diagnostics']])


if __name__ == '__main__':
    unittest.main()
