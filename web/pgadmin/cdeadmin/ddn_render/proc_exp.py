##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Experiment records, ``exp.record@1`` (``rendering-experiment.md``, ``expRecord`` in ``graph-profiles.ts``, the kinds, checks and trees in ``profiles/src/exp.ts``, the rules in ``EXP-RULES.md``).

A tree for each hypothesis: under it its experiments, under each experiment its success criteria and observations. A decision is a badge on the hypothesis card with the reason
beneath. The tree, the cards and the links are those of the impact map (``proc_impact``) with other kinds, no margin words and the badge. Nothing here decides a hypothesis
or says whether a criterion was met."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_impact as impact
from . import proc_kit_quality as kit

KINDS: dict[str, impact.Style] = {
    'hypothesis': impact.KINDS['goal'], 'experiment': impact.KINDS['actor'], 'criterion': impact.KINDS['impact'], 'observation': impact.KINDS['deliverable']}
PARENT_KINDS = {'hypothesis': (), 'experiment': ('hypothesis',), 'criterion': ('experiment',), 'observation': ('experiment',)}
DECISIONS = ('accept', 'reject', 'inconclusive')
STATUS = ('planned', 'running', 'done')
NAMES = {'hypothesis': 'Hypothesis', 'experiment': 'Experiment', 'criterion': 'Criterion', 'observation': 'Observation'}
BADGES = {'accept': ('#dcfce7', '#15803d'), 'reject': ('#fee2e2', '#b91c1c'), 'inconclusive': ('#f1f5f9', '#64748b')}
FIELDS = ('owner', 'method', 'status', 'date', 'source', 'reason', 'note')
LABELS = {'owner': 'Owner: ', 'method': 'Method: ', 'status': 'Status: ', 'date': 'Date: ', 'source': 'Source: ', 'reason': 'Reason: '}


def caption(hypotheses: int, experiments: int, criteria: int, observations: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s, %s' % (plural(hypotheses, 'hypothesis', 'hypotheses'), plural(experiments, 'experiment', 'experiments'), plural(criteria, 'criterion', 'criteria'),
                               plural(observations, 'observation', 'observations'))


def analyse(inputs: Sequence[Mapping[str, Any]], links: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """``computeExp``: the trees, the counts and the diagnostics. Each input has ``key``, ``title``, ``kind`` and the texts of ``FIELDS`` plus ``decision``."""
    shape = impact.tree(inputs, links, tuple(KINDS), PARENT_KINDS)
    issues: list[dict[str, Any]] = []
    nodes = [{**n, **{f: impact.clean(n.get(f)) for f in (*FIELDS, 'decision')}, **shape[n['key']]} for n in inputs]
    impact.judge_shape(inputs, shape, 'EXP', 'hypothesis, experiment, criterion or observation', 'hypothesis', PARENT_KINDS,
                       {'hypothesis': 'nothing', 'experiment': 'a hypothesis', 'criterion': 'an experiment', 'observation': 'an experiment'},
                       {'hypothesis': 'An', 'experiment': 'An', 'criterion': 'A', 'observation': 'An'}, issues)
    kind_of = {n['key']: n['kind'] for n in nodes}
    by_key = {n['key']: n for n in nodes}
    for n in nodes:
        kind = n['kind']
        if n['decision']:
            if kind and kind != 'hypothesis':
                issues.append(impact._issue('DDN-EXP-DECISION', 'A decision is written on hypotheses only, and this node is %s %s' % ('an' if kind in ('experiment', 'observation') else 'a', kind), n['key']))
            elif kind == 'hypothesis' and n['decision'] not in DECISIONS:
                issues.append(impact._issue('DDN-EXP-DECISION', '"%s" is not a decision word: use accept, reject or inconclusive (it is drawn as written)' % n['decision'], n['key'], True))
        if n['status']:
            if kind and kind != 'experiment':
                issues.append(impact._issue('DDN-EXP-STATUS', 'A status is written on experiments only, and this node is %s %s' % ('an' if kind in ('hypothesis', 'observation') else 'a', kind), n['key']))
            elif kind == 'experiment' and n['status'] not in STATUS:
                issues.append(impact._issue('DDN-EXP-STATUS', '"%s" is not a status word: use planned, running or done (it is drawn as written)' % n['status'], n['key']))
        if kind == 'hypothesis':
            experiments = [by_key[c] for c in n['children'] if kind_of[c] == 'experiment']
            if n['decision'] and not any(kind_of[c] == 'observation' for e in experiments for c in e['children']):
                issues.append(impact._issue('DDN-EXP-OBSERVATION', 'A decision is recorded without any observation under its experiments; this does not judge the decision, it only notes that no observation is written', n['key']))
            if n['decision'] and not n['reason']:
                issues.append(impact._issue('DDN-EXP-REASON', 'This decision has no reason: set x_exp.reason to say, in your own words, why', n['key']))
            if not experiments:
                issues.append(impact._issue('DDN-EXP-EMPTY', 'This hypothesis has no experiment: add the experiment you run or plan to run under it', n['key']))
        if kind == 'experiment' and not any(kind_of[c] == 'criterion' for c in n['children']):
            issues.append(impact._issue('DDN-EXP-CRITERION', 'No success criterion written for this experiment: add what would count as success, in words', n['key']))

    def count(kind: str) -> int:
        return sum(1 for n in nodes if n['kind'] == kind)
    return {'nodes': nodes, 'hypotheses': count('hypothesis'), 'experiments': count('experiment'), 'criteria': count('criterion'), 'observations': count('observation'), 'issues': issues}


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    objects, ends = impact.objects_and_ends(view, document)
    setting = lambda r: kit.section(r.props, 'x_exp')
    result = analyse([{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'decision': setting(o).get('decision'),
                       **{f: setting(o).get(f) for f in FIELDS}} for o in objects], [(e[1].id, e[2].id) for e in ends if e])
    diagnostics.extend(result['issues'])
    details = {n['key']: [(LABELS.get(f, '') + n[f]) for f in FIELDS if n[f]] for n in result['nodes']}
    badges = {n['key']: 'Decision: ' + n['decision'] for n in result['nodes'] if n['decision']}
    text = caption(result['hypotheses'], result['experiments'], result['criteria'], result['observations'])
    items = impact.draw(view, document, objects, ends, result['nodes'], KINDS, details, text, 0.0, None, badges, BADGES, NAMES)
    return (items, None) if items else None
