##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The five standard templates (docs/REPORTING.md section 10, RP-LIB, RP-D3, RP-D13, RP-D27).

Standard templates are shipped with the application, read-only and versioned; a person uses one by **copying** it (the copy is theirs, starts at WIP version 1 and
remembers the standard version and a hash of every block as copied). When the application ships a newer version, ``update_plan`` compares block by block, with
the hash saying which side changed, and ``apply_update`` takes the person's choice per block (keep mine, take new, or show both); nothing merges automatically.

A section whose data source does not exist is written as a visible **gap** text that says what is
missing, and a prompted field beside it so the person can fill the section by hand: a standard template never invents data (RP-D8).
"""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any, Mapping

from .model import normalize

VERSION = 2          # 2 (28 December 2026): the incident record, backup proof and Health Reporter trends are real sources, so those sections are tables, not gaps


def _h(i, level, *parts):
    return {'id': i, 'type': 'heading', 'level': level, 'text': [p if isinstance(p, dict) else {'text': p} for p in parts]}


def _t(i, *parts, **extra):
    return dict({'id': i, 'type': 'text', 'content': [p if isinstance(p, dict) else {'text': p} for p in parts]}, **extra)


def _gap(i, what):
    return _t(i, 'Not available yet: %s. This section is left for you to fill in by hand.' % what, sensitive=False)


def _p(i, label, guidance, needed=False):
    return {'id': i, 'type': 'prompt', 'label': label, 'guidance': guidance, 'needed_to_send': needed}


def _table(i, source, caption, columns, **extra):
    return dict({'id': i, 'type': 'table', 'source': source, 'caption': caption, 'columns': [{'field': c, 'label': c} for c in columns]}, **extra)


def _assets(kind):
    return {'kind': 'assets', 'asset_type': kind}


_SIGN = {'id': 'sign', 'type': 'sign_off', 'approvers': [{'name': 'Reviewer', 'role': 'Replace with the person who signs this report off'}]}
_PERIOD = {'key': 'period', 'label': 'Period', 'type': 'period', 'required': True}


def _incident():
    return {'name': 'Incident report', 'description': 'What happened, who was affected, why, and what changes.', 'classification': 'Confidential',
            'parameters': [{'key': 'incident', 'label': 'Incident (its identifier)', 'type': 'text', 'required': True}, {'key': 'owner', 'label': 'Incident owner', 'type': 'person'}],
            'blocks': [
                _h('title', 1, 'Incident report: ', {'field': 'param:incident'}),
                _t('prepared', 'Prepared ', {'field': 'meta:generated_at'}, ' by ', {'field': 'meta:author'}, '. Owner: ', {'field': 'param:owner', 'bold': True}),
                _h('summary-h', 2, 'Summary'),
                _table('record', {'kind': 'incidents', 'report': 'timeline', 'param': 'incident'}, 'Timeline of the incident', ['When (UTC)', 'Source', 'What', 'State', 'Detail']),
                _p('impact', 'Impact', 'Who was affected, what they could not do, and for how long.', True),
                _p('cause', 'Cause', 'What triggered the incident.'),
                _p('root', 'Root cause', 'Why it was possible: the underlying condition.'),
                _p('resolution', 'Resolution', 'What was done to restore service, and when.', True),
                _h('activity-h', 2, 'Recent activity in Studio'),
                _table('activity', {'kind': 'journal', 'days': 7}, 'Your recorded activity in the last 7 days', ['When', 'Kind', 'Outcome', 'What happened', 'Target']),
                _h('follow-h', 2, 'Follow-up actions'),
                _p('follow', 'Follow-ups', 'Each action, its owner and its due date.'),
                _SIGN]}


def _access():
    return {'name': 'Access review and audit evidence', 'description': 'Who can do what on a server, and the evidence of recent changes.', 'classification': 'Restricted',
            'parameters': [{'key': 'server', 'label': 'Server (id)', 'type': 'number', 'required': True}, {'key': 'reviewer', 'label': 'Reviewer', 'type': 'person'}],
            'blocks': [
                _h('title', 1, 'Access review: ', {'field': 'meta:generated_at'}),
                _t('scope', 'Reviewer: ', {'field': 'param:reviewer', 'bold': True}, '. The accounts below are as the server reports them at the time shown; a server that has no accounts '
                   '(SQLite, DuckDB) or manages them through its own provider says so in the table instead of showing rows.'),
                _h('accounts-h', 2, 'Accounts, roles and privileges'),
                _table('accounts', {'kind': 'principals', 'sid': 1}, 'Accounts', ['Name', 'Host', 'Kind', 'Administrator', 'Locked', 'Roles held', 'System privileges'], sensitive=True),
                _h('changes-h', 2, 'Changes made in Studio in the last 30 days'),
                _table('changes', {'kind': 'journal', 'days': 30, 'category': 'operation'}, 'Operations', ['When', 'Outcome', 'What happened', 'Engine', 'Target']),
                _h('backup-h', 2, 'Backup proof'),
                _table('backup', {'kind': 'backup', 'report': 'latest', 'days': 90}, 'The newest backup and restore test of each server', ['Server', 'Last backup (UTC)', 'Backup result', 'Last restore test (UTC)', 'Restore test result', 'Proof']),
                _p('findings', 'Findings', 'Accounts or privileges that should change, and why.'),
                _p('decision', 'Decision', 'What the reviewer decided for each finding.', True),
                _SIGN]}


def _register():
    return {'name': 'Asset register and expiries', 'description': 'Every asset of the main types, with what expires or renews.', 'classification': 'Internal',
            'parameters': [],
            'blocks': [
                _h('title', 1, 'Asset register'),
                _t('as-of', 'As of ', {'field': 'meta:as_of'}, '.'),
                _h('servers-h', 2, 'Servers'), _table('servers', _assets('Server'), 'Servers', ['Name', 'Status', 'Host name', 'Operating system', 'Owner', 'Support ends']),
                _h('databases-h', 2, 'Databases'), _table('databases', _assets('Database'), 'Databases', ['Name', 'Status', 'Engine', 'Version', 'Host', 'Owner', 'Support ends']),
                _h('certificates-h', 2, 'Certificates'), _table('certificates', _assets('Certificate'), 'Certificates', ['Name', 'Subject', 'Issuer', 'Expires', 'Owner'],
                                                                 sort=[{'field': 'Expires'}]),
                _h('licences-h', 2, 'Licences'), _table('licences', _assets('Licence'), 'Licences', ['Name', 'Vendor', 'Product', 'Seats', 'Renews', 'Owner'], sort=[{'field': 'Renews'}]),
                _h('contracts-h', 2, 'Contracts'), _table('contracts', _assets('Contract'), 'Contracts', ['Name', 'Vendor', 'Ends', 'Value', 'Owner'], sort=[{'field': 'Ends'}]),
                _h('domains-h', 2, 'Domains'), _table('domains', _assets('Domain'), 'Domains', ['Name', 'Registrar', 'Expires', 'Auto renew', 'Owner'], sort=[{'field': 'Expires'}]),
                _SIGN]}


def _estate():
    return {'name': 'Estate summary for management', 'description': 'The databases and servers, their support dates, and what needs attention.', 'classification': 'Internal',
            'parameters': [dict(_PERIOD), {'key': 'owner', 'label': 'Prepared for', 'type': 'person'}],
            'blocks': [
                _h('title', 1, 'Estate summary: ', {'field': 'param:period'}),
                _t('prepared', 'Prepared for ', {'field': 'param:owner', 'bold': True}, ' on ', {'field': 'meta:generated_at'}, '.'),
                _h('connections-h', 2, 'Registered connections'),
                _table('connections', {'kind': 'connections'}, 'Connections', ['Connection', 'Engine', 'State']),
                _h('databases-h', 2, 'Databases and support dates'),
                _table('databases', _assets('Database'), 'Databases', ['Name', 'Engine', 'Version', 'Host', 'Owner', 'Support ends'], sort=[{'field': 'Support ends'}]),
                _h('servers-h', 2, 'Servers'),
                _table('servers', _assets('Server'), 'Servers', ['Name', 'Operating system', 'Owner', 'Support ends'], sort=[{'field': 'Support ends'}]),
                _h('backup-h', 2, 'Backup proof'),
                _table('backup', {'kind': 'backup', 'report': 'latest', 'days': 90}, 'The newest backup and restore test of each server', ['Server', 'Last backup (UTC)', 'Backup result', 'Last restore test (UTC)', 'Restore test result', 'Proof']),
                _h('incidents-h', 2, 'Incidents and recurring causes'),
                _table('incidents', {'kind': 'incidents', 'report': 'list', 'days': 90}, 'Incidents in the last 90 days', ['Started (UTC)', 'Title', 'Severity', 'State', 'Cause', 'To resolve (min)']),
                _table('causes', {'kind': 'incidents', 'report': 'causes', 'days': 90}, 'Recurring causes, last 90 days', ['Cause', 'Incidents', 'Resolved', 'Mean time to resolve (min)', 'Longest to resolve (min)']),
                _p('attention', 'What needs attention', 'The items management should act on this period.', True),
                _SIGN]}


def _health():
    return {'name': 'Availability and health', 'description': 'Availability, alerts and trends for a host, service or group.', 'classification': 'Internal',
            'parameters': [dict(_PERIOD), {'key': 'subject', 'label': 'Host, service or group', 'type': 'text', 'required': True}],
            'blocks': [
                _h('title', 1, 'Availability and health: ', {'field': 'param:subject'}),
                _t('period', 'Period: ', {'field': 'param:period', 'bold': True}, '. Generated ', {'field': 'meta:generated_at'}, '.'),
                _h('avail-h', 2, 'Availability'), _table('avail', {'kind': 'health', 'report': 'availability', 'days': 30}, 'Availability of every monitored object, last 30 days', ['Object', 'Kind', 'Available (%)', 'Problem time (min)', 'Scheduled downtime (min)', 'Unknown time (min)']),
                _h('alerts-h', 2, 'Alert history'), _table('alerts', {'kind': 'health', 'report': 'alerts', 'days': 30}, 'State changes, last 30 days', ['When (UTC)', 'Object', 'Event', 'State', 'Detail']),
                _h('trend-h', 2, 'Trends'), _table('trends', {'kind': 'health', 'report': 'trends', 'days': 30}, 'Availability of every monitored object for each of the last 30 days', ['Day (UTC)', 'Object', 'Kind', 'Available (%)', 'Scheduled downtime (min)', 'Unknown time (min)']),
                _p('notes', 'Notes', 'Anything that explains the figures: maintenance windows, known causes.'),
                _SIGN]}


BUILDERS = {'incident': _incident, 'access_review': _access, 'asset_register': _register, 'estate_summary': _estate, 'availability_health': _health}


def get(key: str) -> dict[str, Any]:
    if key not in BUILDERS:
        raise KeyError(key)
    content = normalize(BUILDERS[key]())
    return content


def catalog() -> list[dict[str, Any]]:
    out = []
    for key in BUILDERS:
        c = get(key)
        out.append({'key': key, 'name': c['name'], 'description': c['description'], 'version': VERSION, 'classification': c['classification'], 'standard': True, 'blocks': len(c['blocks'])})
    return out


def block_hash(block: Mapping) -> str:
    return hashlib.sha256(json.dumps(block, sort_keys=True).encode()).hexdigest()[:16]


def copy_of(key: str, name: str | None = None) -> dict[str, Any]:
    """The content of a user's copy of a standard template: its own life, with the provenance (RP-D13)."""
    content = get(key)
    content['copied_from'] = {'key': key, 'version': VERSION, 'blocks': {b['id']: block_hash(b) for b in _flatten(content['blocks'])}}
    if name:
        content['name'] = name
    return normalize(content)


def _flatten(blocks):
    for b in blocks:
        yield b
        if b.get('blocks'):
            yield from _flatten(b['blocks'])


def update_plan(template: Mapping) -> dict[str, Any]:
    """What a newer standard version would change in a copy, block by block (RP-D27). A block is ``unchanged``, ``changed_by_standard`` (take it freely),
    ``changed_by_you`` (the standard did not change it: nothing to decide), ``both_changed`` (keep mine, take new or show both), ``added`` or ``removed_by_standard``."""
    origin = template.get('copied_from')
    if not origin or origin['key'] not in BUILDERS:
        return {'available': False, 'reason': 'This template is not a copy of a standard template.', 'blocks': []}
    current = get(origin['key'])
    if VERSION <= origin['version']:
        return {'available': False, 'reason': 'This copy is based on the newest standard version.', 'blocks': [], 'from_version': origin['version'], 'to_version': VERSION}
    base, mine, new = origin['blocks'], {b['id']: b for b in _flatten(template['blocks'])}, {b['id']: b for b in _flatten(current['blocks'])}
    rows = []
    for bid, block in new.items():
        if bid not in mine:
            rows.append({'id': bid, 'status': 'added' if bid not in base else 'removed_by_you', 'type': block['type'], 'new': block})
            continue
        std_changed = block_hash(block) != base.get(bid)
        my_changed = block_hash(mine[bid]) != base.get(bid)
        status = 'both_changed' if std_changed and my_changed else 'changed_by_standard' if std_changed else 'changed_by_you' if my_changed else 'unchanged'
        rows.append({'id': bid, 'status': status, 'type': block['type'], 'mine': mine[bid], 'new': block})
    for bid, block in mine.items():
        if bid not in new and bid in base:
            rows.append({'id': bid, 'status': 'removed_by_standard', 'type': block['type'], 'mine': block})
    return {'available': True, 'from_version': origin['version'], 'to_version': VERSION, 'blocks': rows}


def apply_update(template: Mapping, choices: Mapping[str, str]) -> dict[str, Any]:
    """Build the updated content from the person's choices: ``keep_mine`` (default), ``take_new`` or ``show_both`` (the standard's block is added after mine, marked in
    its own text). Every block that needs a decision must have one; nothing merges automatically."""
    plan = update_plan(template)
    if not plan['available']:
        raise ValueError(plan['reason'])
    need = {r['id'] for r in plan['blocks'] if r['status'] in ('both_changed', 'removed_by_standard', 'removed_by_you')}
    missing = need - set(choices)
    if missing:
        raise ValueError('Choose keep mine, take new or show both for %d block(s) that both sides changed.' % len(missing))
    if any(v not in ('keep_mine', 'take_new', 'show_both') for v in choices.values()):
        raise ValueError('A choice is keep_mine, take_new or show_both.')
    out = copy.deepcopy(dict(template))
    result = []
    by_id = {r['id']: r for r in plan['blocks']}
    new_blocks = get(template['copied_from']['key'])['blocks']
    for block in new_blocks:
        row = by_id.get(block['id'])
        choice = choices.get(block['id'], 'take_new' if row and row['status'] in ('changed_by_standard', 'added') else 'keep_mine')
        mine = row.get('mine') if row else None
        if mine is None:
            if row and row['status'] == 'removed_by_you' and choice == 'keep_mine':
                continue
            result.append(block)
        elif choice == 'take_new':
            result.append(block)
        elif choice == 'show_both':
            result.append(mine)
            twin = copy.deepcopy(block)
            twin['id'] = (block['id'] + '-new')[:40]
            result.append(twin)
        else:
            result.append(mine)
    for r in plan['blocks']:
        if r['status'] == 'removed_by_standard' and choices.get(r['id']) != 'take_new':
            result.append(r['mine'])                                   # the standard dropped it; the person keeps theirs unless they accept the removal
    out['blocks'] = result
    out['copied_from'] = {'key': template['copied_from']['key'], 'version': VERSION, 'blocks': {b['id']: block_hash(b) for b in _flatten(get(template['copied_from']['key'])['blocks'])}}
    return normalize(out)
