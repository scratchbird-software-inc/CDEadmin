"""The documentation types (``doc.explain``, ``doc.howto``, ``doc.publish``, ``doc.reference``, ``doc.topicmap``, ``doc.tutorial`` and ``term.glossary``)
against the reference drawings of the notation, and what their rules promise: what is counted, what is refused, which diagnostic says so, and that no authored
text is lost."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import parse, proc_doc_common as common, proc_doc_explain, proc_doc_howto, proc_doc_publish  # noqa: E402
from pgadmin.cdeadmin.ddn_render import proc_doc_reference, proc_doc_topicmap, proc_doc_tutorial, proc_term_glossary, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = {'doc.explain@1': 31, 'doc.howto@1': 32, 'doc.publish@1': 40, 'doc.reference@1': 27, 'doc.topicmap@1': 38, 'doc.tutorial@1': 33, 'term.glossary@1': 27}


def record(key, role='object', title=None, family='', members=(), ends=(), **fields):
    props = {'title': key if title is None else title, 'metadata': {family: fields}}
    if members:
        props['members'] = {'items': [{'id': m} for m in members]}
    return parse.Record('relation' if ends else 'element', key, role, props, endpoints=list(ends))


def view_of(module, records, **options):
    """What a module draws of some records: its items, its diagnostics as (code, severity, target) and all its texts in one line."""
    view = parse.Record('view', 'view', '', {'projection': {'options': options}})
    sink = []
    drawn = module.build(view, {'records': records}, sink)
    return (drawn or ([], None))[0], [(d['code'].replace('SBN-', ''), d['severity'], d['target']) for d in sink], words(drawn[0] if drawn else [])


def words(items):
    return ' '.join(run['text'] for i in items for p in i['primitives'] for run in p.get('runs', ()))


def issues_for(prefix):
    sink = []
    return common.Issues(prefix, sink, parse.Record('view', 'view', '', {})), lambda: [(d['code'].split('-', 2)[2], d['severity'], d['target']) for d in sink]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_matches(self):
        names = sorted(f[:-5] for f in os.listdir(conformance.CONFORMANCE / 'sbn') if f.endswith('.sbnd'))
        found = {}
        for name in names:
            found.setdefault(conformance.profile_of(name), []).append(name)
        for profile, count in CASES.items():
            with self.subTest(profile=profile):
                self.assertEqual(len(found[profile]), count)
                self.assertEqual({n: v for n in found[profile] if (v := conformance.verdict(n)) != 'ok'}, {})

    def test_what_is_only_missing_becomes_an_error_in_a_review(self):
        for case, code in (('2702-howto-goal-missing', 'SBN-HOWTO-GOAL'), ('2754-explain-no-question', 'SBN-EXPLAIN-QUESTION'),
                           ('2674-tutorial-title-missing', 'SBN-TUTORIAL-TUTORIAL'),
                           ('2739-docref-kind-missing', 'SBN-REFDOC-KIND'), ('2806-topicmap-body-missing', 'SBN-TOPICMAP-BODY'),
                           ('2839-publish-missing-audiences', 'SBN-PUBLISH-PROFILE'),
                           ('1794-term-no-record', 'SBN-TERM-RECORD')):
            text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
            with self.subTest(case=case):
                for review, severity in ((False, 'warning'), (True, 'error')):
                    self.assertEqual({d['severity'] for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code') == code}, {severity})

    def test_a_warning_of_the_glossary_stays_a_warning_in_a_review(self):
        text = (conformance.CONFORMANCE / 'sbn' / '1783-term-cycle.sbnd').read_text()
        self.assertEqual([d['severity'] for d in scene.build_scene(text, review=True)['diagnostics'] if d.get('code') == 'SBN-TERM-BROADER'], ['warning'])


class Shared(unittest.TestCase):
    def test_whole_numbers(self):
        self.assertEqual([common.whole_number(v, 99) for v in (1, '7', ' 12 ', 99, 3.0)], [1, 7, 12, 99, 3])
        self.assertEqual([common.whole_number(v, 99) for v in (0, 100, '07', 1.5, 'two', True, None, '')], [None] * 8)
        self.assertEqual(common.whole_number('0007', 9999, zeros=True), 7)

    def test_a_view_with_no_element_draws_nothing(self):
        for module in (proc_doc_explain, proc_doc_howto, proc_doc_publish, proc_doc_reference, proc_doc_topicmap, proc_doc_tutorial, proc_term_glossary):
            self.assertEqual(view_of(module, [])[:2], ([], []))


class Pages(unittest.TestCase):
    def test_an_explanation_reads_one_question(self):
        issues, found = issues_for('EXPLAIN')
        proc_doc_explain.read([record('q', family='x_explain', kind='question'), record('r', family='x_explain', kind='question')], [], issues)
        self.assertEqual(found(), [('QUESTION', 'error', 'r'), ('EMPTY', 'warning', 'view')])

    def test_the_steps_of_a_how_to_stand_in_their_order_and_a_second_use_of_an_order_is_left_out(self):
        issues, found = issues_for('HOWTO')
        steps = [record(k, family='x_howto', kind='step', order=n, action='Do it.') for k, n in (('b', 2), ('a', '1'), ('again', 2), ('bad', 'two'))]
        read = proc_doc_howto.read([record('g', family='x_howto', kind='goal'), *steps], issues)
        self.assertEqual([x['key'] for x in read['steps']], ['a', 'b'])
        self.assertEqual(sorted(found()), [('STEP', 'error', 'again'), ('STEP', 'error', 'bad')])
        self.assertEqual(len(read['lost']), 2)

    def test_a_tutorial_reports_a_gap_in_the_order(self):
        issues, found = issues_for('TUTORIAL')
        steps = [record(k, family='x_tutorial', kind='step', order=n, action='Do it.', outcome='Done.') for k, n in (('a', 1), ('b', 3))]
        read = proc_doc_tutorial.read([record('t', 'container', family='x_tutorial', members=('a', 'b'), kind='tutorial', audience='New users'), *steps],
                                      issues)
        self.assertEqual([x['key'] for x in read['steps']], ['a', 'b'])
        self.assertEqual(found(), [('ORDER', 'warning', 't')])

    def test_a_topic_is_published_only_where_audience_and_variant_match(self):
        profile = {'audiences': {'admin': 'Admin'}, 'variants': {}}
        topic = {'for': {}, 'variant': {}, 'required': True}
        self.assertEqual(proc_doc_publish.cell(topic, profile), (True, 'in: all audiences; all variants'))
        self.assertEqual(proc_doc_publish.cell({**topic, 'for': {'user': 'user'}}, profile), (False, 'out: no audience match; required topic lost'))


class Reference(unittest.TestCase):
    def entries(self, *names):
        return [record('s', 'container', 'Settings', 'x_refdoc', names, kind='section'),
                *(record(n, title=n.rstrip('_'), family='x_refdoc', kind='entry', type='text', definition='About ' + n) for n in names)]

    def test_a_repeated_name_is_drawn_and_marked(self):
        _, found, text = view_of(proc_doc_reference, self.entries('zoom', 'Zoom_'))
        self.assertEqual(found, [('REFDOC-DUPLICATE', 'error', 'Zoom_')])
        self.assertIn('duplicate name', text)
        self.assertIn('1 section, 2 entries, order authored', text)

    def test_the_options_choose_and_sort_the_entries(self):
        _, found, text = view_of(proc_doc_reference, self.entries('b', 'a', 'c'), include='B; A; nowhere', order='alphabetical')
        self.assertEqual(found, [('REFDOC-OPTION', 'error', 'view')])
        self.assertIn('2 of 3 entries selected, order alphabetical', text)
        self.assertLess(text.index('About a'), text.index('About b'))
        self.assertNotIn('About c', text)
        self.assertIn('include names no entry: nowhere', text)

    def test_entries_over_the_limit_are_listed_by_name(self):
        _, found, text = view_of(proc_doc_reference, self.entries(*('e%d' % i for i in range(122))))
        self.assertEqual(found, [('REFDOC-LIMIT', 'error', 'view')])
        self.assertEqual(text.count('Over the limit of 120 entries, not drawn:'), 2)


class TopicMap(unittest.TestCase):
    def draw(self, maps, includes, topics=('t',), **options):
        records = [record(m, 'container', family='x_topicmap', kind='map', id='id-' + m) for m in maps]
        records += [record(t, family='x_topicmap', kind='topic', id='id-' + t, body='Text.') for t in topics]
        records += [record('%s-%s' % (a, z), 'assoc', ends=(a, z), family='x_topicmap', kind='include', order=n) for a, z, n in includes]
        return view_of(proc_doc_topicmap, records, **options)

    def test_a_topic_is_shown_once_and_then_reused(self):
        _, found, text = self.draw(('book', 'part'), (('book', 'part', 2), ('book', 't', 1), ('part', 't', 1)))
        self.assertEqual(found, [])
        self.assertIn('2.1 t: reused, shown at 1', text)
        self.assertIn('also in 1 map', text)

    def test_a_cycle_is_named_and_not_followed(self):
        _, found, text = self.draw(('a', 'b'), (('a', 'b', 1), ('b', 'a', 1), ('b', 't', 2)))
        self.assertEqual(found, [('TOPICMAP-CYCLE', 'error', 'b-a')])
        self.assertIn('a includes b includes a', text)

    def test_the_root_option_and_what_it_leaves_out(self):
        _, found, text = self.draw(('a', 'b'), (('a', 't', 1), ('b', 't', 1)), root='ID-B')
        self.assertEqual(found, [])
        self.assertIn('Outline of b', text)
        self.assertIn('Map a (id-a): not reached from the root.', text)
        self.assertEqual(self.draw(('a',), (('a', 't', 1),), root='none')[1], [('TOPICMAP-ROOT', 'error', 'view')])

    def test_an_order_that_is_no_number_stands_last_and_is_still_drawn(self):
        _, found, text = self.draw(('a',), (('a', 't', 'later'), ('a', 'u', 5)), topics=('t', 'u'))
        self.assertEqual(found, [('TOPICMAP-ORDER', 'error', 'a-t')])
        self.assertLess(text.index(' 1 u '), text.index(' 2 t '))
        self.assertIn('not read: later', text)


class Glossary(unittest.TestCase):
    def draw(self, *terms):
        return view_of(proc_term_glossary, [record(k, family='x_term', kind='term', definition='What it is.', **f) for k, f in terms], term_record='Words')

    def test_links_match_a_label_or_an_id_and_the_others_are_marked(self):
        _, found, text = self.draw(('Water', {'id': 'w'}), ('Rain', {'related': ' WATER; W; Snow'}))
        self.assertEqual(found, [('TERM-LINK', 'warning', 'Rain')])
        self.assertEqual(text.count('related: T1 Water'), 2)
        self.assertIn('not in this glossary', text)
        self.assertIn('2 terms; 3 links, 1 unmatched', text)

    def test_a_cycle_is_reported_once_and_shown_once_more(self):
        _, found, text = self.draw(('a', {'broader': 'c'}), ('b', {'broader': 'a'}), ('c', {'broader': 'b'}))
        self.assertEqual(found, [('TERM-BROADER', 'warning', 'view')])
        self.assertEqual(text.count('(repeats)'), 1)

    def test_only_the_three_status_words_count(self):
        _, found, text = self.draw(('a', {'status': 'approved'}), ('b', {'status': 'Approved'}))
        self.assertEqual(found, [('TERM-STATUS', 'error', 'b')])
        self.assertIn('2 terms: approved 1; 0 links, 0 unmatched', text)

    def test_the_outline_is_bounded_and_long_chains_are_followed(self):
        # two parents a level: 2 ** 40 lines if they were all followed
        ladder = [set() if i < 2 else {i - 2 - i % 2, i - 1 - i % 2} for i in range(80)]
        children = [[i for i, above in enumerate(ladder) if p in above] for p in range(80)]
        lines, stopped = proc_term_glossary.outline(ladder, children, 500)
        self.assertEqual((len(lines), stopped), (500, True))
        chain = [set() if not i else {i - 1} for i in range(3000)]
        lines, stopped = proc_term_glossary.outline(chain, [[i + 1] if i < 2999 else [] for i in range(3000)])
        self.assertEqual((len(lines), lines[-1], stopped), (3000, (2999, 2999, False), False))


if __name__ == '__main__':
    unittest.main()
