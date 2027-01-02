##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Takes catalogs, data and designs back out of notation files, and combines a person's edits with a new capture of the database.

Every function gets a workspace that came from outside, has it checked by :mod:`sbn_reader`, and accepts only the exact facts Studio writes
(``ddn_source.record_definition`` and its callers). Anything else is refused. What the facts mean is for the callers to check.
"""
import hashlib
import json
import re
import time

from . import ddn_source as ddn
from .sbn_reader import Refused, TooLong, admit, exact, target

ENGINES = ('firebird', 'postgresql', 'mysql', 'mariadb', 'duckdb', 'sqlite')
# The words of docs/en_US/ddn_physical_schema_vocabulary.rst. Their values are passed on as they are; the callers check and interpret them.
PHYSICAL = ('physical_kind', 'physical_name', 'rename_from', 'columns_json', 'unique', 'method', 'predicate', 'expression', 'referenced_columns_json', 'on_delete',
            'on_update', 'drop', 'drop_confirmation', 'descending', 'inactive', 'index_type', 'prefix_lengths_json', 'directions_json', 'visible', 'enforced')


def _check(good):
    if not good:
        raise Refused('The facts in this document are not complete or not as Studio writes them')


def _integer(value):
    return type(value) is int and abs(value) < 2 ** 53


def _loads(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError, RecursionError):
        raise Refused('The facts in this document are not readable') from None


def _mapped(row):
    """The block and the record of a fact about the database. Every declaration in a catalog or data file has to be one."""
    facts = exact(row.facts) if row.role == 'record' else None
    _check(facts is not None)
    block, record = facts.get('block'), facts.get('record')
    _check(isinstance(block, str) and isinstance(record, dict))
    return facts, block, record


def _definitions(documents):
    return ((name, document, row) for name, document in documents.items() for row in document.records if row.kind == 'definition')


def catalog(snapshot, engine, seconds=60):
    """``{'provenance': text, 'rows': [...]}`` of a catalog document."""
    _check(engine in ENGINES)
    provenance, rows, identities, uids = None, [], set(), set()
    for name, document, row in _definitions(admit(snapshot, 'scratchrobin.%s.catalog' % engine, seconds)):
        facts, block, record = _mapped(row)
        _check('module' in facts)
        if block == 'provenance':
            _check(provenance is None and row.id == 'provenance.capture')
            _check(record.get('mapping') == 'scratchrobin.%s.catalog@1' % engine and isinstance(record.get('native_json'), str))
            provenance = record['native_json']
            continue
        _check(re.fullmatch(r'catalog_[1-9][0-9]*', block))
        if row.id == block + '.empty' and 'resource_id' not in record:
            continue
        _check(set(record) == {'kind', 'native_json', 'path_json', 'resource_id', 'system'} and all(isinstance(value, str) for value in record.values()))
        _check(record['resource_id'] and record['kind'] and record['system'] in ('true', 'false', 'unknown'))
        uid, title = facts.get('uid'), row.facts.get('title')
        _check(isinstance(uid, str) and isinstance(title, str) and record['resource_id'] not in identities and uid not in uids)
        identities.add(record['resource_id'])
        uids.add(uid)
        place = document.places.get(row.id)
        _check(place is not None and len(rows) < 20000)
        rows.append({**record, 'uid': uid, 'name': _loads(facts['name_json']) if facts.get('name_json') else title,
                     'source_location': {'file': name, 'start': document.units(place[0]), 'end': document.units(place[1]), 'unit': 'utf16-code-units',
                                         'definition_id': row.id}})
    _check(provenance is not None)
    return {'provenance': provenance, 'rows': rows}


def firebird_data(snapshot, seconds=20):
    """``{'header': text, 'rows': [...]}`` of a static copy of Firebird data."""
    header, rows = None, []
    for _name, _document, row in _definitions(admit(snapshot, 'scratchrobin.firebird.data', seconds)):
        facts, block, record = _mapped(row)
        if block == 'data_info':
            _check(header is None and set(record) == {'header_json'} and isinstance(record['header_json'], str))
            header = record['header_json']
            continue
        _check(re.fullmatch(r'rows_[1-9][0-9]*', block) and set(record) == {'ordinal', 'table_index', 'values_json'} and len(rows) < 100000)
        _check(_integer(record['ordinal']) and _integer(record['table_index']) and isinstance(record['values_json'], str))
        _check(facts.get('uid') == 'firebird-data:%d:%d' % (record['table_index'], record['ordinal']))
        rows.append(record)
    _check(header is not None)
    return {'header': header, 'rows': rows}


def result_data(snapshot, seconds=15):
    """``{'header': text, 'rows': [...], 'native_payload': [...]}`` of a static copy of a query result."""
    header, rows, payload, ordinals = None, [], [], set()
    for _name, _document, row in _definitions(admit(snapshot, 'scratchrobin.result.static', seconds)):
        _facts, block, record = _mapped(row)
        if block == 'native_payload':
            _check(set(record) == {'data', 'encoding', 'ordinal'} and _integer(record['ordinal']) and 1 <= record['ordinal'] <= 4)
            _check(record['encoding'] == 'arrow-ipc-base64' and isinstance(record['data'], str) and re.fullmatch(r'[A-Za-z0-9+/]*={0,2}', record['data']))
            payload.append(record)
        elif block == 'provenance':
            _check(set(record) == {'native_json'} and isinstance(record['native_json'], str) and header in (None, record['native_json']))
            header = record['native_json']
        else:
            _check(block == 'rows')
            identity = row.id[len('rows.'):]
            if identity == 'empty' and not record.get('values_json'):
                continue
            _check(re.fullmatch(r'r_[1-9][0-9]{0,14}', identity) and identity not in ordinals and isinstance(record.get('values_json'), str) and len(rows) < 6000)
            ordinals.add(identity)
            rows.append({'ordinal': int(identity[2:]), 'values': record['values_json'], 'display': {key: value for key, value in record.items() if key != 'values_json'}})
    _check(header is not None)
    for found in (rows, payload):
        found.sort(key=lambda item: item['ordinal'])
        _check([item['ordinal'] for item in found] == list(range(1, len(found) + 1)))
    return {'header': header, 'rows': rows, 'native_payload': payload}


def _physical(native):
    return {name: native[name] for name in PHYSICAL if name in native} if native else {}


def _key(place):
    """The identity of an element as the identities of new columns and connections are made from it. Its form must not change: stored designs depend on it."""
    return json.dumps(list(place), ensure_ascii=False, separators=(',', ':'))


def relations(snapshot, engine, seconds=20):
    """The tables, columns and connections of a design, with the native facts they were captured with."""
    _check(engine in ENGINES)
    documents = admit(snapshot, 'scratchrobin.%s.relations' % engine, seconds)
    mysql = engine in ('mysql', 'mariadb')
    definitions, annotations = {}, {}
    for name, _document, row in _definitions(documents):
        _check((name, row.id) not in definitions and not row.facts.get('written_as_row'))      # a column written as a row has no facts of its own
        definitions[name, row.id] = row
        facts = exact(row.facts)
        if facts is not None:
            record = facts.get('record')
            _check(row.role == 'record' and facts.get('block') == 'relations' and isinstance(facts.get('uid'), str) and isinstance(record, dict) and
                   isinstance(record.get('subject_id'), str))
            subject = name, record['subject_id']
            _check(subject not in annotations)
            annotations[subject] = facts
    rows, drafts, resources, identities, uids = [], [], {}, set(), set()
    for subject, facts in annotations.items():
        definition, native = definitions.get(subject), facts['record']
        _check(definition is not None and native.get('subject_kind') == definition.role and facts['uid'] not in uids)
        uids.add(facts['uid'])
        if 'resource_id' in native:
            _check(isinstance(native['resource_id'], str) and isinstance(native.get('native_json'), str) and native['resource_id'] not in identities)
            identities.add(native['resource_id'])
            resources[subject] = native['resource_id']
            physical = _physical(native)
            rows.append((subject, native, {'resource_id': native['resource_id'], 'uid': facts['uid'], 'native_json': native['native_json'],
                                           **({'physical': physical} if physical else {})}))
            _check(len(rows) <= 20000)
        elif native['subject_kind'] in ('index', 'constraint', 'ref') and 'physical_kind' in native and 'native_json' not in native:
            _check(isinstance(native.get('parent_id'), str) or native['subject_kind'] == 'ref')
            drafts.append((subject, facts['uid'], native))

    parents = {}
    for subject, row in definitions.items():
        if subject in resources and row.role in ('table', 'view'):
            for member in row.facts.get('members') or []:
                parents.setdefault(target(member, row.file, documents), set()).add(subject)

    def ends(subject):
        definition = definitions[subject]
        if not definition.connects or definition.role != 'ref' or len(definition.facts['endpoints']) != 2:
            return None
        source, goal = (resources.get(target(end['definition'], definition.file, documents)) for end in definition.facts['endpoints'])
        return {'source': source, 'target': goal}

    for subject, native, row in rows:
        if isinstance(native.get('parent_id'), str):
            row['parent_resource_id'] = resources.get((subject[0], native['parent_id']))
        found = ends(subject)
        if found:
            row['endpoints'] = found
    physical_drafts = []
    for subject, uid, native in drafts:
        found = ends(subject)
        physical_drafts.append({'uid': uid, 'subject_kind': native['subject_kind'], 'physical': _physical(native), **({'endpoints': found} if found else {}),
                                'parent_resource_id': found['source'] if found else resources.get((subject[0], native.get('parent_id')))})

    field_records, relationships = [], []
    for subject, row in definitions.items():
        if row.role == 'record':
            continue
        facts = annotations.get(subject)
        native = facts['record'] if facts else None
        if row.role == 'field':
            _check(len(parents.get(subject, ())) == 1)
            parent, = parents[subject]
            if facts:
                _check((subject[0], native.get('parent_id')) == parent)
                uid = facts['uid']
            else:                                                        # a column a person drew
                _check(engine in ('mysql', 'mariadb', 'postgresql') and definitions[parent].role == 'table')
                if engine == 'postgresql':
                    digest = hashlib.sha256((_key(parent) + _key(subject)).encode('utf-8')).hexdigest()
                    uid = annotations[parent]['uid'] + ':new:' + '-'.join((digest[:8], digest[8:12], digest[12:16], digest[16:20], digest[20:32]))
                else:
                    uid = 'ddn-new-field:' + _key(subject)
                _check(uid not in uids)
                uids.add(uid)
            field_records.append(_field(row, uid, native or {}, resources[parent]))
        elif row.connects and mysql:
            _check(row.role == 'ref' and len(row.facts['endpoints']) == 2)
            source, goal = (target(end['definition'], row.file, documents) for end in row.facts['endpoints'])
            uid = facts['uid'] if facts else 'ddn-new-relationship:' + _key(subject)
            if not facts:
                _check(uid not in uids)
                uids.add(uid)
            elif 'physical_kind' in native and 'native_json' not in native:
                continue                                                 # a new key that physical_drafts already carries
            physical = _physical(native)
            named = row.facts.get('properties')
            relationships.append({**({'physical': physical} if physical else {}), 'uid': uid, 'from_ref': source[1], 'to_ref': goal[1], 'kind': 'ref',
                                  'enforcement': named.get('enforcement') if isinstance(named, dict) else None,
                                  'native_json': native.get('native_json') if native else None, 'source': resources.get(source), 'target': resources.get(goal)})
        else:
            _check(facts is not None)
    return {'rows': [row for _subject, _native, row in rows], 'fields': [field['uid'] for field in field_records], 'field_records': field_records,
            'physical_drafts': physical_drafts, **({'relationships': relationships} if mysql else {})}


def _field(row, uid, native, parent):
    """A column. What was shortened or put on one line for display gets its full text back, unless a person changed it."""
    original = _loads(native['field_properties_json']) if native.get('field_properties_json') else native.get('field_properties') or {}
    _check(isinstance(original, dict))
    content = row.facts.get('content') or {}
    properties = {key: content[key] for key in ('datatype', 'nullable') if key in content}
    if 'description' in row.facts:
        shown = row.facts['description']
        properties['description'] = original['description'] if 'description' in original and ddn._display(original['description']) == shown else shown
    label = row.facts.get('title', row.name)
    if native.get('field_title_json'):
        title = _loads(native['field_title_json'])
        if label == ddn._label(title):
            label = title
    return {'uid': uid, 'parent_resource_id': parent, 'label': label, 'physical': _physical(native), 'properties': properties,
            'property_names': ['uid', *content, *(['description'] if 'description' in properties else []), *(['shape'] if 'shape' in original else [])]}


def merge(baseline, draft, incoming, seconds=30):
    """A person's design with the facts of a new capture put in, or :class:`Refused` naming the conflicts.

    Only the text of native facts is replaced. Views, appearance, comments and everything else stay as the person wrote them, and something the database no
    longer has is a conflict, never a reason to remove it."""
    end = time.monotonic() + seconds                                     # one limit for the whole job
    before, edited, after = (admit(snapshot, seconds=end - time.monotonic()) for snapshot in (baseline, draft, incoming))
    files, conflicts = dict(draft['files']), []
    for name in dict.fromkeys([*baseline['files'], *incoming['files']]):
        old, local, new = before.get(name), edited.get(name), after.get(name)
        if old is None:
            if local is None:
                files[name] = incoming['files'][name]
            elif files[name] != incoming['files'][name]:
                conflicts.append(name + ': added on both sides')
            continue
        if new is None or local is None or not _modules(old) == _modules(new) == _modules(local):
            conflicts.append(name + ': file removed or native mapping changed')
            continue
        was, now, mine = _native(old), _native(new), _native(local)
        text, edits = files[name], []
        for identity in dict.fromkeys([*was, *now]):
            original, refreshed, retained = (doc.raw(identity) if identity in known else None for doc, known in ((old, was), (new, now), (local, mine)))
            if original == refreshed or retained == refreshed:
                continue
            if retained != original:
                conflicts.append('%s: %s changed on both sides' % (name, identity))
            elif refreshed is None:
                conflicts.append('%s: %s removed from native capture' % (name, identity))
            elif retained is not None:
                edits.append((*local.places[identity], refreshed))
            else:
                edits.append((len(text), len(text), '\n' + refreshed))
        for row in new.records:
            if row.kind == 'view' and row.id not in local.places and row.id in new.places:
                edits.append((len(text), len(text), '\n' + new.raw(row.id)))
        pieces, at = [], len(text)
        for start, stop, piece in sorted(edits, key=lambda edit: -edit[0]):
            pieces += [text[stop:at], piece]
            at = start
        files[name] = text[:at] + ''.join(reversed(pieces))
    if conflicts:
        raise Refused('Design refresh conflicts: ' + '; '.join(conflicts))
    merged = {**draft, 'files': files}
    admit(merged, seconds=end - time.monotonic())
    return merged


def _modules(document):
    found = (exact(row.facts) for row in document.records)
    return {facts['module'] for facts in found if facts and facts.get('module')}


def _native(document):
    """The identities of what came from the database, in order: the facts, what they are about, and data."""
    found = {}
    for row in document.records:
        facts = exact(row.facts)
        if facts is not None:
            found[row.id] = None
            subject = (facts.get('record') or {}).get('subject_id') if isinstance(facts.get('record'), dict) else None
            if subject:
                found[subject] = None
        if row.kind in ('data', 'source'):
            found[row.id] = None
    return [identity for identity in found if identity in document.places]
