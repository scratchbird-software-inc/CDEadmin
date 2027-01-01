"""Public-parser import, exact documentary comparisons and scope rejection."""
import json
import re
from pgadmin.cdeadmin.workspace import ddn_source as ddn
from pgadmin.cdeadmin.workspace.ddn_source import quoted as q
from unittest.mock import patch

import pytest

from tools.tests.test_firebird_catalog_export import export, resource, service
from pgadmin.cdeadmin.workspace.firebird_catalog_import import read_catalog, compare_catalogs
from pgadmin.cdeadmin.workspace.service import ProviderWorkspaceError


def source(rows):
    return export(rows)['snapshot']['files']['catalog.sbnd']


def test_exact_roundtrip_pages_empty_and_large_integers():
    items = [resource('"quoted ü', number=2**100, ddl='CREATE TABLE "x" (v INT128);')]
    items.extend(resource(str(i), ordinal=i) for i in range(205))
    document = read_catalog(source(items))
    assert len(document['rows']) == 206
    assert document['rows']['"quoted ü']['native']['number'] == 2**100
    assert compare_catalogs(document, document)['counts']['equal'] == 206
    assert read_catalog(source([]))['rows'] == {}


def test_comparison_keeps_types_missing_null_and_array_order():
    old = read_catalog(source([resource('change', number=2**100, flag=True, values=[1, 2], optional=None),
                               resource('old'), resource('same')]))
    new = read_catalog(source([resource('change', number=2**100 + 1, flag=1, values=[2, 1]),
                               resource('new'), resource('same')]))
    result = compare_catalogs(old, new)
    assert result['counts'] == {'equal': 1, 'changed': 1, 'document-only': 1, 'current-only': 1}
    assert result['changes'][0]['fields'] == ['native.flag', 'native.number', 'native.optional', 'native.values']
    assert result['mode'] == 'documentary-only'
    assert 'sql' not in result
    new['provenance']['database_target_id'] = 'other'
    with pytest.raises(ValueError, match='different endpoint'):
        compare_catalogs(old, new)


@pytest.mark.parametrize('mutate', [
    lambda text: text.replace('scratchrobin.firebird.catalog@1', 'scratchrobin.firebird.catalog@2'),
    lambda text: text.replace('firebird:endpoint:target:', 'firebird:endpoint:other:'),
    lambda text: text.replace('catalog_1', 'unrelated'),
    lambda text: text + ' data hidden {record a {}}',
    lambda text: 'include "file:///private.sbnd"\n' + text,
    lambda text: text.replace('native_json '+q('{}'), 'native_json '+q('{"a":1,"a":2}')),
    lambda text: text.replace('native_json '+q('{}'), 'native_json '+q('{"a":NaN}')),
    lambda text: text.replace('native_json '+q('{}'), 'native_json '+q('[]')),
    lambda text: text.replace('path_json '+q('["table"]'), 'path_json '+q('[42]')),
    lambda text: text.replace('system "unknown"', 'system "true"'),
    lambda text: text.replace('""objects"":1', '""objects"":0'),
])
def test_malformed_or_inconsistent_documents_are_rejected(mutate):
    text = source([resource('table')])
    altered = mutate(text)
    assert altered != text
    with pytest.raises(ValueError):
        read_catalog(altered)


def test_duplicate_records_and_resource_identity_are_rejected():
    text = source([resource('table'), resource('other')])
    with pytest.raises(ValueError):
        read_catalog(text.replace('resource_id "other"', 'resource_id "table"'))
    start, end = text.index('element "catalog_'), text.index('\nview ')
    with pytest.raises(ValueError):
        read_catalog(text[:start] + text[start:end] + text[start:])


def test_host_authorization_precedes_untrusted_parser_and_route_comes_from_host():
    value, server = service()
    captured = value.export_firebird_catalog(server, {'generation': 'current'})
    text = captured['snapshot']['files']['catalog.sbnd']
    result = value.compare_firebird_catalog(server, {'source': text, 'generation': 'current'})
    assert result['counts']['equal'] == 1
    with pytest.raises(ProviderWorkspaceError):
        value.compare_firebird_catalog(server, {'source': text, 'generation': 'current', 'route': {}})
    value.endpoint_service.workspace.side_effect = RuntimeError('Unauthorized')
    with patch('pgadmin.cdeadmin.workspace.firebird_catalog_import.read_catalog') as parser:
        with pytest.raises(RuntimeError, match='Unauthorized'):
            value.compare_firebird_catalog(server, {'source': text, 'generation': 'current'})
        parser.assert_not_called()


def test_source_bounds_and_parser_unavailability():
    for value in ('', None, 'x' * (8 * 1024 * 1024 + 1)):
        with pytest.raises(ValueError):
            read_catalog(value)
    with pytest.raises(ValueError, match='could not admit'):
        read_catalog(source([]), node='/nonexistent/catalog-node')


def test_paired_parser_character_limit_is_checked_before_starting_a_process():
    with patch('pgadmin.cdeadmin.workspace.firebird_catalog_import.subprocess.run') as runner:
        with pytest.raises(ValueError, match='paired SBN per-file limit'):
            read_catalog('x' * 2000001)
        # Astral characters occupy two UTF-16 units, as counted by the public JS parser.
        with pytest.raises(ValueError, match='paired SBN per-file limit'):
            read_catalog('𝟘' * 1000001)
        runner.assert_not_called()


def imported_workspace(text):
    start=text.index('view "inventory_1"')
    model, view=text[:start],text[start:]
    identities=re.findall(r'^element "(catalog_[^"]+)"',model,re.M)
    view=ddn.header('scratchrobin.firebird.catalog.views')+'include "../models/native.sbnd"\n'+ddn.table_view('inventory_1','Inventory',[ddn.ref(identity,'../models/native.sbnd') for identity in identities],[{'key':'name','label':'Name'}])
    return {'format':'ddn-source-workspace@1','entry':'views/catalog.sbnd','view':'inventory_1',
        'files':{'models/native.sbnd':model,'views/catalog.sbnd':view}}


def test_workspace_imports_preserve_native_records_and_file_locations():
    snapshot = imported_workspace(source([resource('exact ü', number=2**100)]))
    value = read_catalog(json.dumps(snapshot))
    assert value['rows']['exact ü']['native']['number'] == 2**100
    assert value['rows']['exact ü']['source_location']['file'] == 'models/native.sbnd'
    assert compare_catalogs(value, value)['counts']['equal'] == 1


@pytest.mark.parametrize('path', ['../../private.sbnd', 'https://example.org/native.sbnd', 'file:///etc/native.sbnd', '../missing.sbnd'])
def test_imports_cannot_leave_the_admitted_file_set(path):
    snapshot = imported_workspace(source([resource('table')]))
    snapshot['files']['views/catalog.sbnd'] = snapshot['files']['views/catalog.sbnd'].replace('../models/native.sbnd', path)
    with pytest.raises(ValueError):
        read_catalog(json.dumps(snapshot))


def test_invalid_hidden_view_and_import_cycle_are_rejected():
    snapshot = imported_workspace(source([resource('table')]))
    snapshot['files']['views/catalog.sbnd'] += '\nview broken as table.records@1\n    with\n        projection\n            options\n                records\n                    item\n                        id missing\n'
    with pytest.raises(ValueError):
        read_catalog(json.dumps(snapshot))
    snapshot = imported_workspace(source([resource('table')]))
    snapshot['files']['models/native.sbnd'] += '\ninclude "../views/catalog.sbnd"\n'
    assert len(read_catalog(json.dumps(snapshot))['rows']) == 1


def test_invalid_source_retains_coded_file_offset_without_source_text():
    with pytest.raises(ValueError) as failure:
        read_catalog('ddn "0.7"; module "scratchrobin.firebird.catalog"; invalid_secret_source')
    assert 'syntax.statement' in str(failure.value)
    assert 'catalog.sbnd' in str(failure.value)
    assert 'offset' in str(failure.value)
    assert 'invalid_secret_source' not in str(failure.value)


def test_own_export_reads_the_same_rows_and_only_it_skips_verification():
    # SBN's verifier checks what users edit; this process's own export is read back unverified.
    from pgadmin.cdeadmin.workspace import firebird_catalog_import as module
    from pgadmin.cdeadmin.workspace.firebird_catalog_import import read_own_export
    snapshot = export([resource('"quoted ü', number=2**100), resource('plain')])['snapshot']
    calls, run = [], module.subprocess.run
    def recorded(command, *args, **kwargs):
        calls.append(command[3:]); return run(command, *args, **kwargs)
    with patch.object(module.subprocess, 'run', recorded):
        verified = read_catalog(json.dumps(snapshot, ensure_ascii=False))
        own = read_own_export(snapshot, engine='firebird')
    assert calls == [['firebird'], ['firebird', 'own-export']]
    assert own['rows'] == verified['rows'] and own['provenance'] == verified['provenance']
    for supplied in (json.dumps(snapshot), None, [snapshot]):
        with pytest.raises(ValueError, match='in-memory catalog export'):
            read_own_export(supplied, engine='firebird')


def test_catalog_runner_refuses_an_unknown_reading_mode():
    import subprocess
    from pgadmin.cdeadmin.workspace import firebird_catalog_import as module
    snapshot = export([resource('plain')])['snapshot']
    result = subprocess.run([ddn.node_executable('node'), ddn.NODE_HEAP_OPTION, str(module._RUNNER), 'firebird', 'trusted'],
                            input=json.dumps(snapshot), text=True, capture_output=True, env=ddn.runner_environment(), timeout=60)
    assert result.returncode == 1 and json.loads(result.stdout) == {'diagnostics': []}
