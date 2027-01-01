##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""BIM issue coordination, ``bim.issues@1`` (``BIM-ISSUES-RULES.md`` and ``rendering-bim-issues.md``).

The topics as cards in a band for each status word, four tables (comments by topic and time, referenced components, viewpoints, attachments), the report of the
unsupported content and the list of what is not drawn. It is the record as written: no package, geometry or clash is read, and no status or priority word has a
meaning."""

from __future__ import annotations

import datetime
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, wrap_text

KINDS = ('comment', 'component', 'viewpoint', 'attachment')
FIELD_OF = {'author': 'comment', 'at': 'comment', 'ifc_guid': 'component', 'snapshot': 'viewpoint', 'note': 'viewpoint', 'file': 'attachment',
            'supported': 'attachment',
            'reason': 'attachment'}
TOPIC_FIELDS = ('kind', 'status', 'priority', 'topic_type', 'assigned_to', 'creator', 'created', 'due')
MAX_TOPICS, MAX_ROWS, PER_ROW = 40, 200, 3
NO_STATUS, MISSING = 'No status written', 'not written'
STRIPE, GAP = '#0077b6', 8.0
SENTENCE = ('Issue record as written; no geometry is read, no clash is detected and no package is read or written. Created to due is the number of days '
            'from the date of created to the date of due; the comments of a topic are in the order of their time.')
TABLES = (('comment', 'Comments by topic and time', ('Topic', 'Time', 'Author', 'Comment')),
          ('component', 'Referenced components', ('Topic', 'IFC GUID', 'Name', 'In topics')),
          ('viewpoint', 'Viewpoints', ('Topic', 'Viewpoint', 'Snapshot', 'Note')),
          ('attachment', 'Attachments', ('Topic', 'Attachment', 'File', 'Supported', 'Reason')))
TIME = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})(?:T([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?)?')


def time_of(text: str) -> datetime.datetime | None:
    """A time as the rules write it: a real calendar date of the years 1000 to 9999, a time of day without a zone or none."""
    found = TIME.fullmatch(text)
    if found is None or int(found.group(1)) < 1000:
        return None
    try:
        return datetime.datetime(*(int(g or 0) for g in found.groups()))
    except ValueError:
        return None


def counts_text(counts: Mapping[str, int]) -> str:
    return ', '.join(r.plural(counts[k], k) for k in KINDS)


def caption(result: Mapping[str, Any]) -> str:
    return '%s, %s' % (r.plural(len(result['topics']), 'topic'), counts_text({k: len(result['rows'][k]) for k in KINDS}))


def days_text(topic: Mapping[str, Any]) -> str:
    """The days from the date of created to the date of due: a plain number, never judged."""
    start, end = time_of(topic['created']), time_of(topic['due'])
    if start is None or end is None:
        return 'not computed'
    days = (end.date() - start.date()).days
    return '%d %s' % (days, 'day' if abs(days) == 1 else 'days')


def _check_topic(topic: Mapping[str, Any], issues: list[dict[str, Any]]) -> None:
    key = topic['key']
    if topic['kind'] not in ('', 'topic'):
        issues.append(make_issue('SBN-BCF-KIND', 'The kind of a topic must be topic, not %s' % topic['kind'], key, error=True))
    for name, what in (('written', 'title'), ('status', 'status'), ('creator', 'creator'), ('created', 'created time')):
        if not topic[name]:
            issues.append(make_issue('SBN-BCF-TOPIC', 'This topic has no %s' % what, key, incomplete=True))
    for name in ('created', 'due'):
        if topic[name] and time_of(topic[name]) is None:
            issues.append(make_issue('SBN-BCF-TIME', 'The %s time "%s" does not read as a time (YYYY-MM-DD, with Thh:mm or Thh:mm:ss, no zone)' % (name,
                topic[name]), key, error=True))


def _check_item(x: Mapping[str, Any], issues: list[dict[str, Any]]) -> None:
    key, kind = x['key'], x['kind']

    def missing(code: str, what: str) -> None:
        issues.append(make_issue(code, 'This %s has no %s' % (kind, what), key, incomplete=True))

    if kind == 'comment':
        for name, what in (('title', 'text'), ('author', 'author'), ('at', 'time')):
            if not x[name]:
                missing('SBN-BCF-COMMENT', what)
        if x['at'] and time_of(x['at']) is None:
            issues.append(make_issue('SBN-BCF-TIME', 'The time "%s" does not read as a time (YYYY-MM-DD, with Thh:mm or Thh:mm:ss, no zone)' % x['at'], key,
                                     error=True))
    elif kind == 'component':
        for name, what in (('title', 'name'), ('ifc_guid', 'IFC GUID')):
            if not x[name]:
                missing('SBN-BCF-COMPONENT', what)
        if x['ifc_guid'] and not re.fullmatch(r'[0-9A-Za-z_$]{22}', x['ifc_guid']):
            issues.append(make_issue('SBN-BCF-COMPONENT', 'The IFC GUID "%s" is not 22 characters from 0-9 A-Z a-z _ $' % x['ifc_guid'], key, error=True))
    elif kind == 'viewpoint':
        if not x['snapshot']:
            missing('SBN-BCF-VIEWPOINT', 'snapshot')
        elif not x['snapshot'].lower().endswith(('.png', '.jpg', '.jpeg')):
            issues.append(make_issue('SBN-BCF-VIEWPOINT', 'The snapshot "%s" is not a PNG or JPEG file name' % x['snapshot'], key))
    else:
        if not x['file']:
            missing('SBN-BCF-ATTACHMENT', 'file')
        if not x['supported']:
            missing('SBN-BCF-ATTACHMENT', 'word for supported (yes or no)')
        elif x['supported'] not in ('yes', 'no'):
            issues.append(make_issue('SBN-BCF-ATTACHMENT', 'The word for supported, "%s", is not yes or no' % x['supported'], key, error=True))
        elif x['supported'] == 'no' and not x['reason']:
            missing('SBN-BCF-ATTACHMENT', 'reason, and it is marked supported no')


def _parts(kind: str, x: Mapping[str, Any], in_topics: Mapping[str, set[str]]) -> list[str]:
    """The cells of a row after the topic."""
    if kind == 'comment':
        return [x['at'] or MISSING, x['author'] or MISSING, x['title'] or 'no text']
    if kind == 'component':
        return [x['ifc_guid'] or MISSING, x['title'] or 'no name', str(len(in_topics[x['ifc_guid']])) if x['ifc_guid'] else '-']
    if kind == 'viewpoint':
        return [x['title'], x['snapshot'] or MISSING, x['note']]
    word = x['supported']
    return [x['title'], x['file'] or MISSING, word if word in ('yes', 'no') else '%s (not read)' % word if word else MISSING, x['reason']]


def analyse(topics_in: Sequence[Mapping[str, Any]], objects: Sequence[Mapping[str, Any]], nested: Sequence[str] = ()) -> dict[str, Any]:
    """The topics, the rows of the four tables, the lines of what is not drawn and the checks. A topic has ``key``, ``title``, ``written`` (the title as
    written) and the fields of ``TOPIC_FIELDS``; an object has ``key``, ``title``, ``kind``, the fields of ``FIELD_OF``, ``topic`` (the key of the topic that
    holds it, or None) and ``inner`` (an object lists it). ``nested`` holds the keys of the topics inside a topic."""
    issues: list[dict[str, Any]] = []
    left_out: list[str] = []
    topics = [{**{n: clean_text(t.get(n)) for n in TOPIC_FIELDS}, 'key': t['key'], 'title': t['title'], 'written': t.get('written', t['title']),
               'number': i + 1,
               'counts': dict.fromkeys(KINDS, 0)} for i, t in enumerate(topics_in)]
    by_key = {t['key']: t for t in topics}
    inner = set(nested)
    titles: set[str] = set()
    for t in topics:
        _check_topic(t, issues)
        if t['key'] in inner:
            issues.append(make_issue('SBN-BCF-OUTSIDE', 'A topic stands inside a topic: it is read as a topic of its own', t['key'], error=True))
        name = r.squeeze(t['written'])
        if name and name in titles:
            issues.append(make_issue('SBN-BCF-DUPLICATE', 'Two topics have the title "%s"' % t['written'], t['key']))
        titles.add(name)
    held: dict[str, list[dict[str, Any]]] = {t['key']: [] for t in topics}
    for o in objects:
        x = {**{n: clean_text(o.get(n)) for n in FIELD_OF}, 'key': o['key'], 'title': clean_text(o.get('title')), 'kind': clean_text(o.get('kind'))}
        topic, kind, name = by_key.get(o.get('topic') or ''), x['kind'], x['title'] or 'no title'
        if topic is None:
            where = 'inside an object' if o.get('inner') else 'outside every topic'
            issues.append(make_issue('SBN-BCF-OUTSIDE', 'This element stands %s and is not read' % where, x['key'], error=True))
            left_out.append('Outside every topic, not read%s: %s' % (' as ' + kind if kind else '', name))
        elif not kind:
            issues.append(make_issue('SBN-BCF-KIND', 'This element has no kind (comment, component, viewpoint or attachment) and is not read', x['key'],
                                     incomplete=True))
            left_out.append('No kind written: %s' % name)
        elif kind not in KINDS:
            issues.append(make_issue('SBN-BCF-KIND', 'The kind "%s" is not comment, component, viewpoint or attachment; the element is not read' % kind,
                                     x['key'], error=True))
            left_out.append('%s (kind written: %s)' % (name, kind))
        else:
            held[topic['key']].append(x)
            topic['counts'][kind] += 1
            _check_item(x, issues)
    rows: dict[str, list[dict[str, Any]]] = {k: [] for k in KINDS}
    in_topics: dict[str, set[str]] = {}
    for t in topics:
        for x in held[t['key']]:
            for name, kind in FIELD_OF.items():
                if x[name] and kind != x['kind']:
                    article = 'an' if x['kind'] == 'attachment' else 'a'
                    issues.append(make_issue('SBN-BCF-KIND', '%s is not a field of %s %s and is not read' % (name, article, x['kind']), x['key'], error=True))
                    left_out.append('T%d, %s %s: %s is not a field of %s %s (not read): %s'
                                    % (t['number'], x['kind'], '"%s"' % x['title'] if x['title'] else 'with no title', name, article, x['kind'], x[name]))
            if x['kind'] == 'component' and x['ifc_guid']:
                own = in_topics.setdefault(x['ifc_guid'], set())
                if t['key'] in own:
                    issues.append(make_issue('SBN-BCF-DUPLICATE', 'The IFC GUID "%s" is written twice in this topic' % x['ifc_guid'], x['key']))
                own.add(t['key'])
        mine = {k: [x for x in held[t['key']] if x['kind'] == k] for k in KINDS}
        when = {x['key']: time_of(x['at']) for x in mine['comment']}
        mine['comment'].sort(key=lambda x: (when[x['key']] is None, when[x['key']]
                                            or datetime.datetime.max))       # a stable sort: the order written stays for equal times
        for k in KINDS:
            rows[k] += [{'topic': t, 'item': x} for x in mine[k]]
    for k in KINDS:
        for row in rows[k]:
            row['cells'] = ['T%d' % row['topic']['number'], *_parts(k, row['item'], in_topics)]
    if len(topics) > MAX_TOPICS:
        issues.append(make_issue('SBN-BCF-LIMIT', 'More than %d topics: the others are not drawn as cards and are listed' % MAX_TOPICS, None))
        left_out += ['Not drawn as a card (more than %d topics): T%d %s' % (MAX_TOPICS, t['number'], t['title'] or 'no title') for t in topics[MAX_TOPICS:]]
    for k in KINDS:
        if len(rows[k]) > MAX_ROWS:
            issues.append(make_issue('SBN-BCF-LIMIT', 'More than %d %ss: the others are listed under the picture' % (MAX_ROWS, k), None))
            left_out += ['Not drawn (more than %d %ss): %s' % (MAX_ROWS, k, ', '.join(c for c in row['cells'] if c)) for row in rows[k][MAX_ROWS:]]
    if not topics:
        issues.append(make_issue('SBN-BCF-EMPTY', 'No topic is written', None))
    return {'topics': topics, 'rows': rows, 'left_out': left_out, 'issues': issues}


def bands(topics: Sequence[Mapping[str, Any]]) -> list[tuple[str, list[Mapping[str, Any]]]]:
    """The topics by status word, in the order the words first appear and named by the first spelling; those with no status last."""
    found: dict[str, tuple[str, list[Mapping[str, Any]]]] = {}
    for t in topics:
        found.setdefault(r.squeeze(t['status']), (t['status'] or NO_STATUS, []))[1].append(t)
    bare = found.pop('', None)
    return [*found.values(), *([bare] if bare else [])]


def unsupported(result: Mapping[str, Any]) -> list[str]:
    rows = result['rows']['attachment']
    marked = [row for row in rows if row['item']['supported'] == 'no']
    return ['Marked supported no: %d of %s.' % (len(marked), r.plural(len(rows), 'attachment')),
            *['T%d, %s: %s' % (row['topic']['number'], row['item']['file'] or 'no file', row['item']['reason'] or 'no reason written') for row in marked]]


def _card_parts(t: Mapping[str, Any]) -> tuple[str, list[str]]:
    lines = ['%s: %s' % (label, t[name] or MISSING) for label, name in (('Priority', 'priority'), ('Type', 'topic_type'), ('Assigned to', 'assigned_to'),
                                                                        ('Creator', 'creator'),
                                                                        ('Created', 'created'), ('Due', 'due'))]
    return 'T%d %s' % (t['number'], t['title'] or 'no title'), [*lines, 'Created to due: ' + days_text(t), counts_text(t['counts'])]


def _cards(topics: Sequence[Mapping[str, Any]], y: float) -> tuple[list[dict[str, Any]], float, float]:
    """The bands with their cards, the end of the last and the width of the widest band."""
    parts = {t['key']: _card_parts(t) for t in topics}
    card_w = max(220.0, 18.0 + max((w for head, lines in parts.values() for w in (r.widest(head, 12), *(r.widest(ln, 11) for ln in lines))), default=0.0))
    out: list[dict[str, Any]] = []
    wide = 0.0
    for name, members in bands(topics):
        out.append(r.title_item('%s: %s' % (name, r.plural(len(members), 'topic')), y))
        y += 21
        for start in range(0, len(members), PER_ROW):
            texts = [(wrap_text(head, card_w - 18, 12), [ln for p in lines for ln in wrap_text(p, card_w - 18, 11)])
                     for head, lines in (parts[t['key']] for t in members[start:start + PER_ROW])]
            height = max(12.0 + 15 * len(a) + 4 + 14 * len(b) for a, b in texts)
            for i, (head, lines) in enumerate(texts):
                x = r.LEFT + i * (card_w + GAP)
                out.append(s.item('view', (x, y, card_w, height), [
                    s.rounded(x, y, card_w, height, r.WHITE, r.PALE, 4, 1), s.box(x, y + 1, 6, height - 2, STRIPE, STRIPE, 1),
                    *r.lines_at(head, x + 12, y + 18, 12, **r.BOLD), *r.lines_at(lines, x + 12, y + 6 + 15 * len(head) + 4 + 11, 11)]))
            wide = max(wide, len(texts) * (card_w + GAP) - GAP)
            y += height + GAP
        y += 16 - GAP
    return out, y - 16, wide


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    holder, inside = r.holders(elements)
    topics = [e for e in elements if e.role == 'container']
    objects = [e for e in elements if e.role == 'object']

    def read(e: parse.Record) -> dict[str, Any]:
        return {**s.metadata(e, 'x_bcf'), 'key': e.id, 'title': r.title_written(e)}

    result = analyse([{**read(t), 'title': r.title_shown(t), 'written': r.title_written(t)} for t in topics],
                     [{**read(o), 'topic': holder.get(o.id), 'inner': o.id in inside and o.id not in holder} for o in objects],
                     [t.id for t in topics if t.id in holder])
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    cap = caption(result)
    out = [r.strip(cap, r.TOP), r.text_item(SENTENCE, r.LEFT, r.TOP + 34, 468.0, 11)]
    out[1]['bounds']['width'] = 480.0
    end, wide = r.bottom(out[1]), max(r.whole(cap, 13) + 16.0, 480.0)
    if result['topics']:
        cards, end, width = _cards(result['topics'][:MAX_TOPICS], end + 16)
        out += cards
        wide = max(wide, width)
        for kind, title, heads in TABLES:
            rows = [row['cells'] for row in result['rows'][kind][:MAX_ROWS]]
            out.append(r.title_item(title, end + 24))
            if rows:
                items, end = r.table(heads, rows, end + 45, r.column_widths(heads, rows, 56, 360), first=r.BOLD)
                wide = max(wide, items[0]['bounds']['width'])
            else:
                items = [r.text_item('None written', r.LEFT, end + 45, float(r.whole('None written', 11)), 11)]
                end += 45 + 14
            out += items
    lists = [('Unsupported content', unsupported(result))] if result['topics'] else []
    lists += [('Not drawn', result['left_out'])] if result['left_out'] else []
    for heading, entries in lists:
        out.append(r.list_item(heading, entries, end + 24, wide))
        end = r.bottom(out[-1])
    return [*out, *r.note_items(view, elements, wide)], None
