"""The register types (``bim.issues@1``, ``bim.requirements@1``, ``decision.history@1``, ``org.change@1``, ``rbac.record@1``, ``sup.record@1``) against the
reference scenes of the notation, and the checks, counts and refusals their rules promise."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_bim_issues as issues, proc_bim_requirements as requirements, scene  # noqa: E402
from pgadmin.cdeadmin.ddn_render import proc_decision_history as decisions, proc_org_change as change  # noqa: E402
from pgadmin.cdeadmin.ddn_render import proc_rbac_record as access, proc_sup_record as supplier  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = {'bim.issues@1': 32, 'bim.requirements@1': 40, 'decision.history@1': 36, 'org.change@1': 35, 'rbac.record@1': 27, 'sup.record@1': 29}


def found(result):
    return sorted((i['code'].split('-', 2)[2], i['severity'], i['target']) for i in result['issues'])


def obj(key, kind, title=None, **fields):
    return {'key': key, 'kind': kind, 'title': key if title is None else title, **fields}


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_matches(self):
        names: dict[str, list[str]] = {profile: [] for profile in CASES}
        for path in sorted((conformance.CONFORMANCE / 'sbn').glob('*.sbnd')):
            profile = conformance.profile_of(path.stem)
            if profile in names:
                names[profile].append(path.stem)
        self.assertEqual({profile: len(cases) for profile, cases in names.items()}, CASES)
        verdicts = {n: conformance.verdict(n) for cases in names.values() for n in cases}
        self.assertEqual({n: v for n, v in verdicts.items() if v != 'ok'}, {})

    def test_what_is_missing_is_an_error_only_in_a_review(self):
        for case, code in (('1696-rbac-no-record', 'SBN-RBAC-RECORD'), ('1644-sup-no-record', 'SBN-SUP-RECORD'),
                           ('2296-orgchange-kind-missing', 'SBN-ORGCHANGE-KIND')):
            text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
            for review, severity in ((False, 'warning'), (True, 'error')):
                got = [d['severity'] for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code') == code]
                self.assertEqual(got, [severity], (case, review))


class Access(unittest.TestCase):
    def test_grants_are_placed_by_title_and_inheritance_is_never_resolved(self):
        r = access.analyse([obj('a', 'role', 'Staff', holders='Ana; Ben;'), obj('b', 'role', 'Manager', holders='Ana', inherits=' staff ; Nobody'),
                            obj('s', 'resource', 'Orders'),
                            obj('g', 'grant', role='STAFF ', resource='orders', actions='read'),
                            obj('h', 'grant', role='Staff', resource='Till', actions='read', effect='deny')], 'R')
        self.assertEqual([(g['row'], g['column']) for g in r['grants']], [(0, 0), (0, None)])
        self.assertEqual(r['roles'][1]['held'], ['Staff', 'Nobody'])
        self.assertEqual(found(r), [('INHERIT', 'warning', 'b'), ('RESOURCE', 'warning', 'h')])
        self.assertEqual(access.caption(r), '2 roles, 1 resource, 2 grants: 1 allow, 1 deny; 3 holders written')

    def test_a_cycle_is_reported_once_at_its_first_role(self):
        r = access.analyse([obj(k, 'role', holders='x', inherits=i) for k, i in (('a', 'b'), ('b', 'c'), ('c', 'd'), ('d', 'b'), ('e', 'e'))], 'R')
        self.assertEqual(found(r), [('INHERIT', 'warning', 'b'), ('INHERIT', 'warning', 'e')])
        self.assertEqual(access.cycles([[1], [0], [3], [2], [0]]), [0, 2])
        self.assertEqual(access.cycles([[i + 1] for i in range(5000)] + [[0]]), [0])              # no recursion

    def test_conflicts_words_and_empty_record(self):
        grants = [obj('g%d' % i, 'grant', role='a', resource='s', actions=words, effect=effect)
                  for i, (words, effect) in enumerate((('read; write', ''), ('read', 'deny'), ('read', 'allow'), ('Read', 'permit'), ('none; read', 'allow'),
                                                       ('', 'deny')))]
        r = access.analyse([obj('a', 'role', holders='x'), obj('s', 'resource'), *grants], 'R')
        self.assertEqual(found(r), [('ACTION', 'error', 'g3'), ('ACTION', 'warning', 'g4'), ('ACTION', 'warning', 'g5'), ('CONFLICT', 'warning', 'g1'),
                                    ('EFFECT', 'error', 'g3')])
        self.assertEqual(found(access.analyse([], '')), [('EMPTY', 'warning', None), ('RECORD', 'warning', None)])


class Supplier(unittest.TestCase):
    def test_numbers_matches_and_caption(self):
        r = supplier.analyse([obj('a', 'commitment', id='K1', party='buyer', status='open', agreed='both'),
                              obj('b', 'commitment', id='k1 ', party='Seller', status='Open'),
                              obj('c', 'issue', commitment='k1', raised='Else', status='open'),
                              obj('d', 'handoff', commitment='K9', **{'from': 'Buyer', 'to': 'buyer '})], 'R', 'Buyer', 'Seller')
        self.assertEqual([x['concerns'] for x in (*r['issue'], *r['handoff'])], ['C1 K1', 'K9'])
        self.assertEqual(found(r), [('COMMITMENT', 'warning', 'd'), ('DUPLICATE', 'warning', 'b'), ('PARTY', 'warning', 'c'), ('PARTY', 'warning', 'd'),
                                    ('STATUS', 'error', 'b')])
        self.assertEqual(supplier.caption(r), '2 commitments, 1 issue, 1 handoff: open 1, issue open 1; 1 confirmed by both')

    def test_evidence_dispute_and_words(self):
        r = supplier.analyse([obj('a', 'commitment', status='delivered'), obj('b', 'commitment', status='disputed', agreed='both'),
                              obj('c', 'issue', agreed='yes'), obj('d', '')], 'R', 'B', 'S')
        self.assertEqual(found(r), [('AGREED', 'error', 'c'), ('DISPUTED', 'warning', 'b'), ('EVIDENCE', 'warning', 'a'), ('KIND', 'warning', 'd')])
        self.assertEqual(found(supplier.analyse([], '', 'B', '')), [('EMPTY', 'warning', None), ('RECORD', 'warning', None), ('RECORD', 'warning', None)])


class Change(unittest.TestCase):
    def test_impacts_links_and_counts(self):
        r = change.analyse('C', [obj('g', 'group', 'Sales  team'), obj('i', 'impact', group='sales team'), obj('j', 'impact', group='Nobody'),
                                 obj('c', 'concern', raised_by='Mira'),
                                 obj('v', 'intervention', owner='Jo', due='May', status='done')],
                           [{'key': 'l', 'from': 'v', 'to': 'c'}, {'key': 'm', 'from': 'v', 'to': 'c'}, {'key': 'n', 'from': 'c', 'to': 'v'}])
        self.assertEqual(change.caption(r), '1 group, 1 impact, 1 concern, 1 intervention, 0 outcomes')
        self.assertEqual(found(r), [('IMPACT', 'error', 'j'), ('LINK', 'error', 'm'), ('LINK', 'error', 'n')])
        self.assertEqual([x['title'] for x in r['concern'][0]['linked']], ['v'])
        self.assertEqual(len(r['left_out']), 3)

    def test_numbers_and_their_difference(self):
        def difference(before, after):
            return change.difference_text(change.analyse('C', [obj('o', 'outcome', measure='m', unit='u', before=before, after=after)])['outcome'][0])
        self.assertEqual([difference(*pair) for pair in (('1', '3.5'), ('3', '1'), ('0.1', '0.101'), (2, 2), ('1,5', '2'), ('', '2'))],
                         ['+2.5', '-2', '0', '0', 'no difference', 'no difference'])


class Registers(unittest.TestCase):
    def test_issues_are_read_under_their_topic_and_listed_when_they_are_not(self):
        r = issues.analyse([{'key': 't', 'title': 'Door', 'kind': '', 'status': 'Open'}],
                           [obj('a', 'comment', topic='t', author='Mira', at='2026-02-03'), obj('b', 'comment', topic=None, author='Mira', at='2026-02-03'),
                            obj('c', 'sketch', topic='t'), obj('d', 'comment', topic='t', author='Jo', at='2026-02-30')])
        self.assertEqual(sum(len(rows) for rows in r['rows'].values()), 2)
        self.assertLessEqual({('KIND', 'error', 'c'), ('TIME', 'error', 'd')}, set(found(r)))
        self.assertIn('b', [target for _, _, target in found(r)])
        self.assertTrue(r['left_out'])

    def test_requirements_and_decisions_outside_their_container_are_not_read(self):
        r = requirements.analyse([{'key': 's', 'title': 'Walls', 'ifc_version': 'IFC4'}], [obj('x', 'facet', holder=None)])
        self.assertEqual(len(r['specs']), 1)
        self.assertIn('x', [target for _, _, target in found(r)])
        d = decisions.analyse([{'key': 'd', 'title': 'Use steel'}], [obj('x', 'alternative', holder=None)], [])
        self.assertIn(('OUTSIDE', 'error', 'x'), found(d))

    def test_a_decision_cannot_supersede_itself(self):
        d = decisions.analyse([{'key': 'd', 'title': 'One'}], [], [{'key': 'l', 'from': 'd', 'to': 'd', 'kind': 'supersedes'}])
        self.assertIn('l', [target for _, _, target in found(d)])
        self.assertEqual(d['links'], [])


if __name__ == '__main__':
    unittest.main()
