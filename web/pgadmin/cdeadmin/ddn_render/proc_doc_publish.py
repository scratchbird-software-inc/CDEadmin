##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Conditional publication, ``doc.publish@1`` (``rendering-doc-publish.md``, the rules in ``DOC-PUBLISH-RULES.md``).

A plan for publishing one set of topics to several outputs: a matrix that says in or out for each topic and output profile with the words that decided it, a
table of the profiles, and for each profile the topics it keeps, the required topics it would lose and the references it would leave unresolved. It is not a
publishing tool: nothing is built or sent, a reference is never opened and no audience is inferred."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import TOP
from .proc_support import clean_text

MAX_PROFILES, MAX_TOPICS = 6, 40
COMPUTED = ('A topic is in a profile when its For list is empty or shares a word with the audiences of the profile, and its Variant list is empty or shares a '
            'word with the variants of the '
            'profile. Words are compared ignoring capital letters and extra spaces.',
            'This is a plan that was written by hand: nothing is built, published, sent, graded or certified, and a reference is drawn as written and is '
            'never opened.')
PROBLEM = {'fail': 'error.', 'omit': 'the reference is dropped, a warning.'}


def word_list(text: str, key: str, issues: c.Issues) -> dict[str, str]:
    """The words between semicolons, folded to the word as first written; an empty and a repeated word are left out with a warning."""
    out: dict[str, str] = {}
    for part in text.split(';') if text else ():
        word = ' '.join(part.split())
        if not word:
            issues.warning('WORDS', 'A list has an empty word: it is left out', key)
        elif word.lower() in out:
            issues.warning('WORDS', 'The word "%s" is repeated in a list: it is left out' % word, key)
        else:
            out[word.lower()] = word
    return out


def _word(value: str, allowed: Sequence[str]) -> str:
    """One of the fixed words in lower case, '' for anything else."""
    folded = c.fold(value)
    return folded if folded in allowed else ''


def _profiles(elements: Sequence[parse.Record], issues: c.Issues, lost: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    titles: set[str] = set()
    for number, e in enumerate((e for e in elements if e.role == 'container'), 1):
        x = s.metadata(e, 'x_publish')
        title, kind, policy = c.own_title(e), clean_text(x.get('kind')), c.written(x.get('policy'))
        name = title or 'Profile %d' % number
        if kind not in ('', 'profile'):
            issues.error('KIND', 'The kind "%s" of a container is not profile' % kind, e.id)
        if number > MAX_PROFILES:
            lost.append('%s, profile number %d: beyond the %d profiles drawn, not drawn' % (name, number, MAX_PROFILES))
            continue
        item = {'key': e.id, 'name': name, 'note': clean_text(x.get('note')), 'audiences': word_list(c.written(x.get('audiences')), e.id, issues),
                'variants': word_list(c.written(x.get('variants')), e.id, issues), 'policy': _word(policy, tuple(PROBLEM))}
        item['policy_text'] = item['policy'] or ('not read: ' + policy if policy else 'not written')
        _title(title, 'profile', titles, issues, 'PROFILE', e.id)
        if not item['audiences']:
            issues.missing('PROFILE', 'The profile has no audience', e.id)
        if not policy:
            issues.missing('POLICY', 'The profile has no reference policy (fail or omit)', e.id)
        elif not item['policy']:
            issues.error('POLICY', 'The policy "%s" is not fail or omit' % policy, e.id)
        out.append(item)
    if sum(e.role == 'container' for e in elements) > MAX_PROFILES:
        issues.error('LIMIT', 'More than %d profiles are written: the first %d are drawn' % (MAX_PROFILES, MAX_PROFILES))
    return out


def _title(title: str, what: str, titles: set[str], issues: c.Issues, code: str, key: str) -> None:
    if not title:
        issues.missing(code, 'The %s has no title' % what, key)
    elif c.fold(title) in titles:
        issues.warning('DUPLICATE', 'Two %ss have the title "%s"' % (what, title), key)
    titles.add(c.fold(title))


def _topics(elements: Sequence[parse.Record], issues: c.Issues, other: list[str], lost: list[str]) -> dict[str, dict[str, Any] | None]:
    """The topics by key, in the order written; one beyond the limit is None."""
    out: dict[str, dict[str, Any] | None] = {}
    titles: set[str] = set()
    for e in elements:
        if e.role != 'object':
            continue
        x = s.metadata(e, 'x_publish')
        title, kind, required = c.own_title(e), clean_text(x.get('kind')), c.written(x.get('required'))
        if kind not in ('', 'topic'):
            issues.error('KIND', 'The kind "%s" is not topic: the element is not counted' % kind, e.id)
            other.append('%s, kind %s: not a topic, not counted' % (title or 'Untitled', kind))
            continue
        number = len(out) + 1
        name = title or 'Topic %d' % number
        if number > MAX_TOPICS:
            out[e.id] = None
            lost.append('%s, topic number %d: beyond the %d topics drawn, not drawn' % (name, number, MAX_TOPICS))
            continue
        read = _word(required, ('yes', 'no'))
        if required and not read:
            issues.error('REQUIRED', 'The word "%s" of required is not yes or no: the topic is taken as optional' % required, e.id)
        _title(title, 'topic', titles, issues, 'TOPIC', e.id)
        out[e.id] = {'key': e.id, 'name': name, 'note': clean_text(x.get('note')), 'required': read == 'yes',
                     'for': word_list(c.written(x.get('for')), e.id, issues),
                     'variant': word_list(c.written(x.get('variant')), e.id, issues),
                     'required_text': 'not read: ' + required if required and not read else 'required' if read == 'yes' else 'optional'}
    if len(out) > MAX_TOPICS:
        issues.error('LIMIT', 'More than %d topics are written: the first %d are drawn' % (MAX_TOPICS, MAX_TOPICS))
    return out


def _references(relations: Sequence[parse.Record], elements: Sequence[parse.Record], topics: Mapping[str, dict[str, Any] | None], issues: c.Issues,
                lost: list[str]) -> list[dict[str, Any]]:
    titles = {e.id: c.own_title(e) for e in elements}
    out: list[dict[str, Any]] = []
    pairs: set[tuple[str, str]] = set()
    for r in relations:
        if r.role != 'assoc' or len(r.endpoints) < 2:
            continue
        x = s.metadata(r, 'x_publish')
        kind, note = clean_text(x.get('kind')), clean_text(x.get('note'))
        a, z = r.endpoints[0], r.endpoints[1]
        names = '%s to %s' % tuple(titles.get(k) or 'Untitled' for k in (a, z))
        if kind not in ('', 'ref'):
            why = 'kind %s, not a reference, not counted' % kind
            issues.error('KIND', 'The kind "%s" of a connector is not ref: %s is not counted' % (kind, names), r.id)
        elif a not in topics or z not in topics:
            why = 'not from a topic to a topic, not counted'
            issues.error('LINK', 'The reference %s does not go from a topic to another topic: it is not counted' % names, r.id)
        elif a == z:
            why = 'from a topic to itself, not counted'
            issues.error('LINK', 'The reference %s goes from a topic to itself: it is not counted' % names, r.id)
        elif topics[a] is None or topics[z] is None:
            why = 'its source or its target is not drawn, not counted'                  # the limit itself is the diagnostic
        elif (a, z) in pairs:
            why = 'written twice, counted once'
            issues.warning('DUPLICATE', 'The reference %s is written twice: it is counted once' % names, r.id)
        else:
            pairs.add((a, z))
            out.append({'key': r.id, 'from': topics[a], 'to': topics[z], 'note': note})
            continue
        lost.append('%s%s: %s' % (names, ', note ' + note if note else '', why))
    return out


def cell(topic: Mapping[str, Any], profile: Mapping[str, Any]) -> tuple[bool, str]:
    """Whether a topic is in a profile, and the words of the cell."""
    said, failed = [], []
    for what, mine, theirs in (('audience', topic['for'], profile['audiences']), ('variant', topic['variant'], profile['variants'])):
        shared = [mine[w] for w in mine if w in theirs]
        if mine and not shared:
            failed.append('no %s match' % what)
        said.append('%s %s' % (what, ', '.join(shared)) if shared else 'all %ss' % what)
    if not failed:
        return True, 'in: ' + '; '.join(said)
    return False, 'out: ' + '; '.join([*failed, *(['required topic lost'] if topic['required'] else [])])


def _resolve(profile: dict[str, Any], topics: Sequence[Mapping[str, Any]], references: Sequence[Mapping[str, Any]], issues: c.Issues) -> None:
    """What a profile keeps, loses and leaves unresolved."""
    cells = {t['key']: cell(t, profile) for t in topics}
    profile['cells'] = cells
    profile['kept'] = [t for t in topics if cells[t['key']][0]]
    profile['loss'] = [t for t in topics if t['required'] and not cells[t['key']][0]]
    profile['open'] = [r for r in references if cells[r['from']['key']][0] and not cells[r['to']['key']][0]]
    for topic in profile['loss']:
        issues.error('LOSS', 'The required topic "%s" would be lost from the profile "%s"' % (topic['name'], profile['name']), topic['key'])
    for r in profile['open']:
        report = issues.error if profile['policy'] == 'fail' else issues.warning
        what = {'fail': 'the policy is fail', 'omit': 'the reference is dropped'}.get(profile['policy'], 'the policy is not read')
        report('UNRESOLVED', 'In the profile "%s", %s refers to %s, which is out: %s' % (profile['name'], r['from']['name'], r['to']['name'], what), r['key'])
    if topics and not profile['kept']:
        issues.warning('EMPTY', 'The profile "%s" keeps no topic' % profile['name'], profile['key'])


def _block(profile: Mapping[str, Any], count: int) -> list[str]:
    def names(items: Sequence[Mapping[str, Any]]) -> str:
        return '; '.join(i['name'] for i in items) or 'none'

    problems = ['Reference problem: %s refers to %s, which is out. Policy %s: %s' % (r['from']['name'], r['to']['name'], profile['policy_text'],
                                                                                     PROBLEM.get(profile['policy'], 'policy not read, a warning.'))
                for r in profile['open']]
    return ['Topics (%d of %d): %s' % (len(profile['kept']), count, names(profile['kept'])), 'Required topics lost: ' + names(profile['loss']),
            *(problems or ['Reference problems: none'])]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    if not elements:
        return None
    issues = c.Issues('PUBLISH', diagnostics, view)
    other: list[str] = []
    beyond: list[str] = []
    lost: list[str] = []
    roles = {e.id: e.role for e in elements}
    for key, holder in c.parents(elements).items():
        if roles[key] != 'note':
            issues.error('OUTSIDE', 'This element is written inside a %s' % ('profile' if holder.role == 'container' else 'topic'), key)
    profiles = _profiles(elements, issues, beyond)
    found = _topics(elements, issues, other, beyond)
    topics = [t for t in found.values() if t is not None]
    references = _references(relations, elements, found, issues, lost)
    for profile in profiles:
        _resolve(profile, topics, references, issues)
    if profiles:
        for topic in topics:
            if not topic['required'] and not any(p['cells'][topic['key']][0] for p in profiles):
                issues.warning('UNUSED', 'The topic "%s" is in no profile' % topic['name'], topic['key'])
    for items, what in ((topics, 'topic'), (profiles, 'profile')):
        if not items:
            issues.warning('EMPTY', 'No %s is written' % what)
    page = c.Page(view)
    caption_w = page.caption(', '.join((c.plural(len(topics), 'topic'), c.plural(len(profiles), 'profile'), c.plural(len(references), 'reference'))))
    matrix = c.Table('Topics by profile', ('Topic', 'Required', 'For', 'Variant', *(p['name'] for p in profiles)),
                     [(t['name'], t['required_text'], '; '.join(t['for'].values()) or 'all', '; '.join(t['variant'].values()) or 'all',
                       *(p['cells'][t['key']][1] for p in profiles)) for t in topics])
    table = c.Table('Profiles', ('Profile', 'Audiences', 'Variants', 'Policy', 'Topics in', 'Required lost', 'Unresolved references'),
                    [(p['name'], '; '.join(p['audiences'].values()) or 'not written', '; '.join(p['variants'].values()) or 'none', p['policy_text'],
                      '%d of %d' % (len(p['kept']), len(topics)), str(len(p['loss'])), str(len(p['open']))) for p in profiles])
    end = page.table(table, page.table(matrix, TOP + 28))
    wide = max(matrix.width, table.width, caption_w, 360.0)
    page.lists((('How this was computed', COMPUTED if topics or profiles else ()), *((p['name'], _block(p, len(topics))) for p in profiles),
                ('References', [c.joined(['%s to %s' % (r['from']['name'], r['to']['name']), r['note']]) for r in references]),
                ('Notes', ['%s: %s' % (i['name'], i['note']) for i in (*topics, *profiles) if i['note']]), ('Not drawn', [*other, *beyond, *lost])), end, wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
