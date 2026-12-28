##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The report template (docs/REPORTING.md RP-TPL-01 to RP-TPL-13, RP-D21 to RP-D24, RP-D29, RP-D30).

A template is data, never code: an ordered list of typed **blocks**, **parameters** asked for when a report is generated, a **style**, a
**header and footer**, and a small **sample data set**. Text carries **fields** that are picked from a fixed list (a parameter, a fact about
the report, the current group of a repeat), not typed as expressions. A condition is one of three typed forms (RP-D23); a repeat groups by one
column and goes one level deep. ``normalize`` returns the template in its stored form or raises ``TemplateError`` naming the path that is wrong,
so the designer can say where. The file form is the same JSON (``cdeadmin.report-template.v1``): it holds no credential and no SQL text.
"""

from __future__ import annotations

import base64
import re
import uuid
from typing import Any, Mapping

SCHEMA = 'cdeadmin.report-template.v1'
STATUSES = ('WIP', 'DRAFT', 'PENDING', 'APPROVED')
BLOCK_TYPES = ('heading', 'text', 'table', 'chart', 'image', 'page_break', 'sign_off', 'toc', 'prompt', 'conditional', 'repeat')
PARAM_TYPES = ('text', 'number', 'date', 'period', 'choice', 'person', 'asset_type')
CLASSIFICATIONS = ('Public', 'Internal', 'Confidential', 'Restricted', 'Personal')            # RP-D21
OPERATORS = ('equals', 'not_equals', 'less', 'greater', 'contains')                          # RP-D23
FORMATS = ('text', 'number', 'date', 'percent')
SOURCE_KINDS = ('sample', 'assets', 'display', 'journal', 'connections', 'principals', 'health', 'incidents', 'backup', 'imported')
INCIDENT_REPORTS = ('list', 'timeline', 'causes')
BACKUP_REPORTS = ('records', 'latest')
MAX_IMPORT_SETS = 5
MAX_IMPORT_ROWS = 2000
MAX_IMPORT_COLUMNS = 30
ALIGNS = ('left', 'right', 'centre')
META_FIELDS = ('title', 'template', 'version', 'generated_at', 'as_of', 'author', 'classification')
FOOTER_FIELDS = META_FIELDS + ('page', 'pages')

MAX_BLOCKS = 200
MAX_DEPTH = 2                      # a conditional or a repeat holds blocks; those blocks may hold one more level
MAX_PARAMETERS = 20
MAX_COLUMNS = 30
MAX_SEGMENTS = 60
MAX_TEXT = 2000
MAX_SAMPLE_ROWS = 50
MAX_SAMPLE_COLUMNS = 20
MAX_IMAGE_BYTES = 256 * 1024
IMAGE_TYPES = ('image/png', 'image/jpeg')

_KEY = re.compile(r'^[a-z][a-z0-9_]{0,39}$')
_COLOUR = re.compile(r'^#[0-9a-fA-F]{6}$')
_FONT = re.compile(r"^[A-Za-z0-9 ,.'-]{1,80}$")
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_ID = re.compile(r'^[A-Za-z0-9_-]{1,40}$')
_SQLISH = re.compile(r'^\s*(select|insert|update|delete|with|create|drop|alter|merge|call|execute)\b', re.IGNORECASE)


class TemplateError(ValueError):
    """A template is not valid. ``path`` says where (for example ``blocks[2].columns[0].field``); the message never quotes a value."""

    def __init__(self, message: str, path: str = ''):
        super().__init__(message)
        self.path = path


def _fail(path: str, message: str):
    raise TemplateError('%s%s' % ('%s: ' % path if path else '', message), path)


def _text(value: Any, path: str, *, limit: int = MAX_TEXT, required: bool = False, one_line: bool = False) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            _fail(path, 'is required.')
        return ''
    if not isinstance(value, str):
        _fail(path, 'must be text.')
    if len(value) > limit:
        _fail(path, 'is longer than %d characters.' % limit)
    if _CONTROL.search(value) or (one_line and ('\n' in value or '\r' in value)):
        _fail(path, 'has a control character%s.' % (' or a line break' if one_line else ''))
    return value


def _bool(value: Any, path: str, default: bool = False) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        _fail(path, 'must be true or false.')
    return value


def _int(value: Any, path: str, low: int, high: int, default: int | None = None) -> int:
    if value is None and default is not None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        _fail(path, 'is a whole number from %d to %d.' % (low, high))
    return value


def _choice(value: Any, path: str, allowed: tuple, default: str | None = None) -> str:
    if value is None and default is not None:
        return default
    if value not in allowed:
        _fail(path, 'is one of: %s.' % ', '.join(allowed))
    return value


def _list(value: Any, path: str, limit: int) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        _fail(path, 'must be a list.')
    if len(value) > limit:
        _fail(path, 'has more than %d entries.' % limit)
    return value


def _mapping(value: Any, path: str) -> Mapping:
    if not isinstance(value, Mapping):
        _fail(path, 'must be an object.')
    return value


def _no_unknown(value: Mapping, allowed: set, path: str) -> None:
    extra = sorted(set(value) - allowed)
    if extra:
        _fail(path, 'has a setting this version does not know (%s).' % extra[0])


# -- fields and text -------------------------------------------------------------------------------------------------------------------------------------------
def field_ref(ref: Any, path: str, parameters: set, *, in_repeat: bool, footer: bool = False) -> str:
    """A field is picked from a fixed list: ``param:<key>``, ``meta:<name>``, ``group:value`` (only inside a repeat) or, in a footer, ``page``/``pages``."""
    if not isinstance(ref, str) or ':' not in ref and ref not in ('page', 'pages'):
        _fail(path, 'is a picked field.')
    if ref in ('page', 'pages'):
        if not footer:
            _fail(path, 'page numbers belong in the header or footer.')
        return ref
    kind, _, name = ref.partition(':')
    if kind == 'param' and name in parameters:
        return ref
    if kind == 'meta' and name in META_FIELDS:
        return ref
    if kind == 'group' and name == 'value' and in_repeat:
        return ref
    _fail(path, 'names a field that does not exist here.')


def segments(value: Any, path: str, parameters: set, *, in_repeat: bool, footer: bool = False, required: bool = False) -> list[dict]:
    """Text with fields: a list of ``{'text': ...}`` and ``{'field': ...}``. A plain string is taken as one text segment."""
    if isinstance(value, str):
        value = [{'text': value}] if value.strip() else []
    out = []
    for i, item in enumerate(_list(value, path, MAX_SEGMENTS)):
        where = '%s[%d]' % (path, i)
        item = _mapping(item, where)
        _no_unknown(item, {'text', 'field', 'bold', 'italic'}, where)
        if ('text' in item) == ('field' in item):
            _fail(where, 'is text or a field, not both and not neither.')
        entry: dict[str, Any] = {}
        if 'text' in item:
            entry['text'] = _text(item['text'], where + '.text', one_line=False)
            if _SQLISH.match(entry['text']):
                _fail(where + '.text', 'looks like SQL; a template carries text, not statements.')
        else:
            entry['field'] = field_ref(item['field'], where + '.field', parameters, in_repeat=in_repeat, footer=footer)
        for style in ('bold', 'italic'):
            if _bool(item.get(style), '%s.%s' % (where, style)):
                entry[style] = True
        out.append(entry)
    if required and not out:
        _fail(path, 'is required.')
    return out


# -- sources, conditions -------------------------------------------------------------------------------------------------------------------------------------
class _Sets(dict):
    """The template's sample data sets, carrying its imported spreadsheets so ``source`` can check a name against both without a new argument at every call."""
    imports: dict = {}


def source(value: Any, path: str, samples: Mapping) -> dict:
    imports = getattr(samples, 'imports', {})
    value = _mapping(value, path)
    kind = _choice(value.get('kind'), path + '.kind', SOURCE_KINDS)
    if kind == 'sample':
        _no_unknown(value, {'kind', 'name'}, path)
        name = _text(value.get('name'), path + '.name', limit=40, required=True, one_line=True)
        if name not in samples:
            _fail(path + '.name', 'names a sample data set the template does not have.')
        return {'kind': 'sample', 'name': name}
    if kind == 'assets':
        _no_unknown(value, {'kind', 'asset_type'}, path)
        return {'kind': 'assets', 'asset_type': _text(value.get('asset_type'), path + '.asset_type', limit=80, required=True, one_line=True)}
    if kind == 'journal':
        _no_unknown(value, {'kind', 'days', 'category'}, path)
        return {'kind': 'journal', 'days': _int(value.get('days'), path + '.days', 1, 365, 7),
                'category': _text(value.get('category'), path + '.category', limit=40, one_line=True)}
    if kind == 'health':
        _no_unknown(value, {'kind', 'report', 'days'}, path)
        report = _text(value.get('report'), path + '.report', limit=20, required=True, one_line=True)
        if report not in ('availability', 'alerts', 'trends'):
            _fail(path + '.report', 'must be availability, alerts or trends.')
        return {'kind': 'health', 'report': report, 'days': _int(value.get('days'), path + '.days', 1, 366, 7)}
    if kind == 'incidents':
        _no_unknown(value, {'kind', 'report', 'days', 'param'}, path)
        report = _text(value.get('report'), path + '.report', limit=20, required=True, one_line=True)
        if report not in INCIDENT_REPORTS:
            _fail(path + '.report', 'must be one of: %s.' % ', '.join(INCIDENT_REPORTS))
        if report == 'timeline':
            param = _text(value.get('param'), path + '.param', limit=40, required=True, one_line=True)
            if not _KEY.match(param):
                _fail(path + '.param', 'names a template parameter (lower case letters, digits and underscores).')
            return {'kind': 'incidents', 'report': report, 'param': param}
        return {'kind': 'incidents', 'report': report, 'days': _int(value.get('days'), path + '.days', 1, 3650, 30)}
    if kind == 'backup':
        _no_unknown(value, {'kind', 'report', 'days'}, path)
        report = _text(value.get('report'), path + '.report', limit=20, required=True, one_line=True)
        if report not in BACKUP_REPORTS:
            _fail(path + '.report', 'must be records or latest.')
        return {'kind': 'backup', 'report': report, 'days': _int(value.get('days'), path + '.days', 1, 3650, 90)}
    if kind == 'imported':
        _no_unknown(value, {'kind', 'name'}, path)
        name = _text(value.get('name'), path + '.name', limit=40, required=True, one_line=True)
        if name not in imports:
            _fail(path + '.name', 'names an imported spreadsheet the template does not have.')
        return {'kind': 'imported', 'name': name}
    if kind == 'connections':
        _no_unknown(value, {'kind'}, path)
        return {'kind': 'connections'}
    if kind == 'principals':
        _no_unknown(value, {'kind', 'sid'}, path)
        return {'kind': 'principals', 'sid': _int(value.get('sid'), path + '.sid', 1, 2 ** 31 - 1)}
    _no_unknown(value, {'kind', 'job_id', 'display'}, path)
    return {'kind': 'display', 'job_id': _text(value.get('job_id'), path + '.job_id', limit=80, required=True, one_line=True),
            'display': _text(value.get('display'), path + '.display', limit=120, required=True, one_line=True)}


def _copied_from(value: Any) -> dict | None:
    """Where a copy of a standard template came from (RP-D13, RP-D27): the standard key and version, and a hash of each block as copied so a later update can tell
    which side changed it."""
    if value is None:
        return None
    value = _mapping(value, 'copied_from')
    _no_unknown(value, {'key', 'version', 'blocks'}, 'copied_from')
    blocks = _mapping(value.get('blocks') or {}, 'copied_from.blocks')
    if len(blocks) > MAX_BLOCKS * 4 or any(not _ID.match(str(k)) or not re.fullmatch(r'[0-9a-f]{16}', str(v)) for k, v in blocks.items()):
        _fail('copied_from.blocks', 'is not a map of block ids to hashes.')
    return {'key': _text(value.get('key'), 'copied_from.key', limit=40, required=True, one_line=True), 'version': _int(value.get('version'), 'copied_from.version', 1, 10000, 1),
            'blocks': dict(blocks)}


def condition(value: Any, path: str, parameters: set, samples: Mapping) -> dict:
    """Typed conditions only (RP-D23): rows exist in a source, a field of a source compares to a constant, a parameter equals a value."""
    value = _mapping(value, path)
    kind = _choice(value.get('kind'), path + '.kind', ('rows_exist', 'compare', 'parameter_equals'))
    negate = _bool(value.get('negate'), path + '.negate')
    if kind == 'rows_exist':
        _no_unknown(value, {'kind', 'source', 'negate'}, path)
        return {'kind': kind, 'source': source(value.get('source'), path + '.source', samples), 'negate': negate}
    if kind == 'compare':
        _no_unknown(value, {'kind', 'source', 'field', 'op', 'value', 'negate'}, path)
        return {'kind': kind, 'source': source(value.get('source'), path + '.source', samples),
                'field': _text(value.get('field'), path + '.field', limit=80, required=True, one_line=True),
                'op': _choice(value.get('op'), path + '.op', OPERATORS), 'value': _text(value.get('value'), path + '.value', limit=200, one_line=True),
                'negate': negate}
    _no_unknown(value, {'kind', 'param', 'value', 'negate'}, path)
    param = value.get('param')
    if param not in parameters:
        _fail(path + '.param', 'names a parameter the template does not have.')
    return {'kind': kind, 'param': param, 'value': _text(value.get('value'), path + '.value', limit=200, one_line=True), 'negate': negate}


# -- blocks ------------------------------------------------------------------------------------------------------------------------------------------------------------
def _columns(value: Any, path: str) -> list[dict]:
    out, seen = [], set()
    for i, col in enumerate(_list(value, path, MAX_COLUMNS)):
        where = '%s[%d]' % (path, i)
        col = _mapping(col, where)
        _no_unknown(col, {'field', 'label', 'format', 'align'}, where)
        name = _text(col.get('field'), where + '.field', limit=80, required=True, one_line=True)
        if name in seen:
            _fail(where + '.field', 'is used twice.')
        seen.add(name)
        out.append({'field': name, 'label': _text(col.get('label'), where + '.label', limit=80, one_line=True) or name,
                    'format': _choice(col.get('format'), where + '.format', FORMATS, 'text'),
                    'align': _choice(col.get('align'), where + '.align', ALIGNS, 'left')})
    if not out:
        _fail(path, 'needs at least one column.')
    return out


def _block(raw: Any, path: str, ctx: dict, depth: int, in_repeat: bool, ids: set) -> dict:
    raw = _mapping(raw, path)
    kind = _choice(raw.get('type'), path + '.type', BLOCK_TYPES)
    block_id = raw.get('id') or uuid.uuid4().hex[:12]
    if not isinstance(block_id, str) or not _ID.match(block_id):
        _fail(path + '.id', 'is letters, digits, dashes and underscores.')
    if block_id in ids:
        _fail(path + '.id', 'is used by another block.')
    ids.add(block_id)
    out: dict[str, Any] = {'id': block_id, 'type': kind, 'sensitive': _bool(raw.get('sensitive'), path + '.sensitive')}
    params, samples = ctx['parameters'], ctx['samples']
    common = {'id', 'type', 'sensitive'}

    def known(*names):
        _no_unknown(raw, common | set(names), path)

    if kind == 'heading':
        known('level', 'text')
        out['level'] = _int(raw.get('level'), path + '.level', 1, 4, 1)
        out['text'] = segments(raw.get('text'), path + '.text', params, in_repeat=in_repeat, required=True)
    elif kind == 'text':
        known('content')
        out['content'] = segments(raw.get('content'), path + '.content', params, in_repeat=in_repeat, required=True)
    elif kind == 'table':
        known('source', 'columns', 'sort', 'group_by', 'totals', 'caption', 'max_rows')
        out['source'] = source(raw.get('source'), path + '.source', samples)
        out['columns'] = _columns(raw.get('columns'), path + '.columns')
        fields = {c['field'] for c in out['columns']}
        out['sort'] = []
        for i, item in enumerate(_list(raw.get('sort'), path + '.sort', 5)):
            item = _mapping(item, '%s.sort[%d]' % (path, i))
            if item.get('field') not in fields:
                _fail('%s.sort[%d].field' % (path, i), 'is not one of the table\'s columns.')
            out['sort'].append({'field': item['field'], 'descending': _bool(item.get('descending'), '%s.sort[%d].descending' % (path, i))})
        group = raw.get('group_by')
        if group is not None and group not in fields:
            _fail(path + '.group_by', 'is not one of the table\'s columns.')
        out['group_by'] = group
        out['totals'] = []
        for i, name in enumerate(_list(raw.get('totals'), path + '.totals', MAX_COLUMNS)):
            if name not in fields:
                _fail('%s.totals[%d]' % (path, i), 'is not one of the table\'s columns.')
            out['totals'].append(name)
        out['caption'] = _text(raw.get('caption'), path + '.caption', limit=200, one_line=True)
        out['max_rows'] = _int(raw.get('max_rows'), path + '.max_rows', 1, 5000, 200)
    elif kind == 'chart':
        known('display', 'width', 'alt', 'caption')
        display = _mapping(raw.get('display'), path + '.display')
        _no_unknown(display, {'job_id', 'display'}, path + '.display')
        out['display'] = {'job_id': _text(display.get('job_id'), path + '.display.job_id', limit=80, required=True, one_line=True),
                          'display': _text(display.get('display'), path + '.display.display', limit=120, required=True, one_line=True)}
        out['width'] = _int(raw.get('width'), path + '.width', 20, 100, 100)                          # RP-D30: a share of the page, default full width
        out['alt'] = _text(raw.get('alt'), path + '.alt', limit=300, required=True, one_line=True)      # RP-D30: alternative text is required
        out['caption'] = _text(raw.get('caption'), path + '.caption', limit=200, one_line=True)
    elif kind == 'image':
        known('alt', 'caption', 'media_type', 'data')
        out['alt'] = _text(raw.get('alt'), path + '.alt', limit=300, required=True, one_line=True)
        out['caption'] = _text(raw.get('caption'), path + '.caption', limit=200, one_line=True)
        out['media_type'] = _choice(raw.get('media_type'), path + '.media_type', IMAGE_TYPES)
        data = raw.get('data')
        try:
            decoded = base64.b64decode(data, validate=True) if isinstance(data, str) else b''
        except ValueError:
            decoded = b''
        if not decoded:
            _fail(path + '.data', 'is the picture, base64 encoded.')
        if len(decoded) > MAX_IMAGE_BYTES:
            _fail(path + '.data', 'is larger than %d KB.' % (MAX_IMAGE_BYTES // 1024))
        out['data'] = data
    elif kind in ('page_break',):
        known()
    elif kind == 'toc':
        known('max_level')
        out['max_level'] = _int(raw.get('max_level'), path + '.max_level', 1, 4, 3)
    elif kind == 'sign_off':
        known('approvers', 'self_approval')
        out['self_approval'] = _bool(raw.get('self_approval'), path + '.self_approval')                 # RP-D11: off by default
        out['approvers'] = []
        for i, who in enumerate(_list(raw.get('approvers'), path + '.approvers', 10)):
            who = _mapping(who, '%s.approvers[%d]' % (path, i))
            _no_unknown(who, {'name', 'role'}, '%s.approvers[%d]' % (path, i))
            out['approvers'].append({'name': _text(who.get('name'), '%s.approvers[%d].name' % (path, i), limit=80, required=True, one_line=True),
                                     'role': _text(who.get('role'), '%s.approvers[%d].role' % (path, i), limit=80, one_line=True)})
        if not out['approvers']:
            _fail(path + '.approvers', 'needs at least one named approver.')
    elif kind == 'prompt':
        known('label', 'guidance', 'needed_to_send')
        out['label'] = _text(raw.get('label'), path + '.label', limit=120, required=True, one_line=True)
        out['guidance'] = _text(raw.get('guidance'), path + '.guidance', limit=600)
        out['needed_to_send'] = _bool(raw.get('needed_to_send'), path + '.needed_to_send')            # RP-D24: off by default
    elif kind in ('conditional', 'repeat'):
        if depth >= MAX_DEPTH:
            _fail(path, 'is nested too deeply (a conditional or a repeat holds at most %d levels).' % MAX_DEPTH)
        if kind == 'conditional':
            known('condition', 'blocks')
            out['condition'] = condition(raw.get('condition'), path + '.condition', params, samples)
        else:
            if in_repeat:
                _fail(path, 'a repeat cannot hold another repeat: it goes one level deep.')
            known('source', 'group_by', 'blocks')
            out['source'] = source(raw.get('source'), path + '.source', samples)
            out['group_by'] = _text(raw.get('group_by'), path + '.group_by', limit=80, required=True, one_line=True)
        out['blocks'] = _blocks(raw.get('blocks'), path + '.blocks', ctx, depth + 1, in_repeat or kind == 'repeat', ids)
    return out


def _blocks(value: Any, path: str, ctx: dict, depth: int, in_repeat: bool, ids: set) -> list[dict]:
    items = _list(value, path, MAX_BLOCKS)
    out = [_block(item, '%s[%d]' % (path, i), ctx, depth, in_repeat, ids) for i, item in enumerate(items)]
    ctx['count'] = ctx.get('count', 0) + len(out)
    if ctx['count'] > MAX_BLOCKS:
        _fail(path, 'the template has more than %d blocks.' % MAX_BLOCKS)
    return out


# -- parameters, styles, header and footer, samples ------------------------------------------------------------------------------------------------------------
def _parameters(value: Any, path: str) -> list[dict]:
    out, seen = [], set()
    for i, raw in enumerate(_list(value, path, MAX_PARAMETERS)):
        where = '%s[%d]' % (path, i)
        raw = _mapping(raw, where)
        _no_unknown(raw, {'key', 'label', 'type', 'choices', 'default', 'required'}, where)
        key = raw.get('key')
        if not isinstance(key, str) or not _KEY.match(key):
            _fail(where + '.key', 'is lower case letters, digits and underscores, starting with a letter.')
        if key in seen:
            _fail(where + '.key', 'is used twice.')
        seen.add(key)
        kind = _choice(raw.get('type'), where + '.type', PARAM_TYPES, 'text')
        item = {'key': key, 'label': _text(raw.get('label'), where + '.label', limit=80, required=True, one_line=True), 'type': kind,
                'required': _bool(raw.get('required'), where + '.required')}
        if kind == 'choice':
            choices = [_text(c, '%s.choices[%d]' % (where, j), limit=80, required=True, one_line=True)
                       for j, c in enumerate(_list(raw.get('choices'), where + '.choices', 30))]
            if not choices:
                _fail(where + '.choices', 'needs at least one choice.')
            item['choices'] = choices
        default = raw.get('default')
        item['default'] = None if default in (None, '') else _text(default, where + '.default', limit=200, one_line=True)
        if item['default'] is not None and kind == 'choice' and item['default'] not in item['choices']:
            _fail(where + '.default', 'is not one of the choices.')
        out.append(item)
    return out


def _style(value: Any, path: str) -> dict:
    value = _mapping(value or {}, path)
    _no_unknown(value, {'sans', 'serif', 'body_size', 'heading_scale', 'colour', 'spacing'}, path)
    out = {}
    for name, default in (('sans', 'Arial, Helvetica, sans-serif'), ('serif', 'Georgia, Times New Roman, serif')):
        text = value.get(name, default)
        if not isinstance(text, str) or not _FONT.match(text):
            _fail('%s.%s' % (path, name), 'is a font family name (letters, digits, spaces, commas).')
        out[name] = text
    out['body_size'] = _int(value.get('body_size'), path + '.body_size', 8, 16, 11)
    scale = value.get('heading_scale', 1.25)
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 1.0 <= scale <= 2.0:
        _fail(path + '.heading_scale', 'is a number from 1 to 2.')
    out['heading_scale'] = float(scale)
    colour = value.get('colour', '#1f2937')
    if not isinstance(colour, str) or not _COLOUR.match(colour):
        _fail(path + '.colour', 'is a colour such as #1f2937.')
    out['colour'] = colour.lower()
    out['spacing'] = _choice(value.get('spacing'), path + '.spacing', ('compact', 'normal', 'relaxed'), 'normal')
    return out


def _band(value: Any, path: str, parameters: set, footer: bool) -> dict:
    value = _mapping(value or {}, path)
    _no_unknown(value, {'left', 'centre', 'right'}, path)
    return {side: segments(value.get(side), '%s.%s' % (path, side), parameters, in_repeat=False, footer=footer) for side in ('left', 'centre', 'right')}


def _samples(value: Any, path: str) -> dict:
    value = _mapping(value or {}, path)
    out = {}
    if len(value) > 10:
        _fail(path, 'has more than 10 sample data sets.')
    for name, sample in value.items():
        where = '%s.%s' % (path, name)
        if not isinstance(name, str) or not _KEY.match(name):
            _fail(path, 'a sample data set is named with lower case letters, digits and underscores.')
        sample = _mapping(sample, where)
        _no_unknown(sample, {'columns', 'rows'}, where)
        columns = [_text(c, '%s.columns[%d]' % (where, i), limit=80, required=True, one_line=True)
                   for i, c in enumerate(_list(sample.get('columns'), where + '.columns', MAX_SAMPLE_COLUMNS))]
        if not columns or len(set(columns)) != len(columns):
            _fail(where + '.columns', 'needs at least one column, each named once.')
        rows = []
        for r, row in enumerate(_list(sample.get('rows'), where + '.rows', MAX_SAMPLE_ROWS)):
            if not isinstance(row, list) or len(row) != len(columns):
                _fail('%s.rows[%d]' % (where, r), 'must have one value for each of the %d columns.' % len(columns))
            rows.append([_text(cell if cell is None else str(cell), '%s.rows[%d][%d]' % (where, r, c), limit=200, one_line=True)
                         for c, cell in enumerate(row)])
        out[name] = {'columns': columns, 'rows': rows}
    return out


def _imports(value: Any, path: str) -> dict:
    """Spreadsheet sheets the person imported into the template (RP-TPL-05): the values as they were read, frozen at ``imported_at``, never refreshed from the file."""
    value = _mapping(value or {}, path)
    if len(value) > MAX_IMPORT_SETS:
        _fail(path, 'has more than %d imported spreadsheets.' % MAX_IMPORT_SETS)
    out = {}
    for name, item in value.items():
        where = '%s.%s' % (path, name)
        if not isinstance(name, str) or not _KEY.match(name):
            _fail(path, 'an imported spreadsheet is named with lower case letters, digits and underscores.')
        item = _mapping(item, where)
        _no_unknown(item, {'columns', 'rows', 'file', 'sheet', 'imported_at'}, where)
        columns = [_text(c, '%s.columns[%d]' % (where, i), limit=80, required=True, one_line=True) for i, c in enumerate(_list(item.get('columns'), where + '.columns', MAX_IMPORT_COLUMNS))]
        if not columns or len(set(columns)) != len(columns):
            _fail(where + '.columns', 'needs at least one column, each named once.')
        rows = []
        for r, row in enumerate(_list(item.get('rows'), where + '.rows', MAX_IMPORT_ROWS)):
            if not isinstance(row, list) or len(row) != len(columns):
                _fail('%s.rows[%d]' % (where, r), 'must have one value for each of the %d columns.' % len(columns))
            rows.append([_text(cell if cell is None else str(cell), '%s.rows[%d][%d]' % (where, r, c), limit=400, one_line=True) for c, cell in enumerate(row)])
        out[name] = {'columns': columns, 'rows': rows, 'file': _text(item.get('file'), where + '.file', limit=120, one_line=True),
                     'sheet': _text(item.get('sheet'), where + '.sheet', limit=80, one_line=True), 'imported_at': _text(item.get('imported_at'), where + '.imported_at', limit=40, one_line=True)}
    return out


def normalize(raw: Any) -> dict:
    """The template in its stored form, or ``TemplateError`` saying where it is wrong."""
    raw = _mapping(raw, '')
    _no_unknown(raw, {'schema', 'name', 'description', 'parameters', 'style', 'header', 'footer', 'classification', 'samples', 'imports', 'blocks', 'automatic_send', 'copied_from'}, '')
    if raw.get('schema', SCHEMA) != SCHEMA:
        _fail('schema', 'is not %s.' % SCHEMA)
    parameters = _parameters(raw.get('parameters'), 'parameters')
    keys = {p['key'] for p in parameters}
    samples = _Sets(_samples(raw.get('samples'), 'samples'))
    samples.imports = _imports(raw.get('imports'), 'imports')
    classification = raw.get('classification')
    if classification is not None and classification not in CLASSIFICATIONS:
        _fail('classification', 'is one of: %s.' % ', '.join(CLASSIFICATIONS))
    ctx = {'parameters': keys, 'samples': samples}
    ids: set = set()
    return {
        'schema': SCHEMA, 'name': _text(raw.get('name'), 'name', limit=120, required=True, one_line=True),
        'description': _text(raw.get('description'), 'description', limit=600), 'classification': classification,
        'parameters': parameters, 'style': _style(raw.get('style'), 'style'),
        'header': _band(raw.get('header'), 'header', keys, footer=True), 'footer': _band(raw.get('footer'), 'footer', keys, footer=True),
        'samples': dict(samples), 'imports': samples.imports, 'blocks': _blocks(raw.get('blocks'), 'blocks', ctx, 0, False, ids),
        'copied_from': _copied_from(raw.get('copied_from')),
        'automatic_send': _bool(raw.get('automatic_send'), 'automatic_send'),            # RP-D14: a template marked so may be sent without a person, once signed off
    }


def blank(name: str) -> dict:
    """A new template: a title heading and nothing else."""
    return normalize({'name': name, 'blocks': [{'type': 'heading', 'level': 1, 'text': [{'field': 'meta:title'}]}]})


def sensitive_blocks(template: Mapping) -> list[dict]:
    """Every block flagged sensitive, with where it is (RP-TPL-10): what the designer marks and the send preview will list."""
    found = []

    def walk(blocks, trail):
        for block in blocks:
            if block.get('sensitive'):
                found.append({'id': block['id'], 'type': block['type'], 'path': trail})
            walk(block.get('blocks', []), trail + [block['type']])
    walk(template.get('blocks', []), [])
    return found


def needed_prompts(template: Mapping) -> list[str]:
    """The ids of prompted fields marked as needed to send (RP-D24)."""
    found = []

    def walk(blocks):
        for block in blocks:
            if block['type'] == 'prompt' and block.get('needed_to_send'):
                found.append(block['id'])
            walk(block.get('blocks', []))
    walk(template.get('blocks', []))
    return found
