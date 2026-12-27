"""Composed operation icons: every operation word has a verb class and every class has a drawn badge."""
import glob
import json
import os
import re

from pgadmin.cdeadmin.operation_icons import (
    operation_icon_key, qualifier_class, qualifier_classes, subject_class, subject_classes, verb_class, verb_classes)

ROOT = os.path.join(os.path.dirname(__file__), '..', '..', 'web', 'pgadmin')
OPERATIONS = sorted(glob.glob(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', '*', 'operations.json')))
JSX = os.path.join(ROOT, 'static', 'js', 'cdeadmin_ui', 'icons', 'operationIcons.jsx')


def _operations():
    for path in OPERATIONS:
        for operation in json.load(open(path, encoding='utf-8'))['operations']:
            yield operation


def test_every_operation_word_is_classified():
    words = {re.split(r'[_\-.]', o['operation_id'])[0] for o in _operations()}
    verbs = json.load(open(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', 'operation_icons.json')))['verbs']
    assert sorted(words - set(verbs)) == []


def test_every_verb_class_has_a_badge_and_every_badge_a_class():
    source = open(JSX, encoding='utf-8').read()
    body = source.split('const GLYPHS = {', 1)[1].split('\n};', 1)[0]
    drawn = set(re.findall(r'^  ([a-z_]+): <', body, re.M))
    assert drawn == set(verb_classes())


def test_every_subject_class_has_a_glyph_and_every_glyph_a_class():
    source = open(JSX, encoding='utf-8').read()
    body = source.split('const SUBJECT_GLYPHS = {', 1)[1].split('\n};', 1)[0]
    drawn = set(re.findall(r'^  ([a-z_]+): <', body, re.M))
    assert drawn == set(subject_classes())
    words = json.load(open(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', 'operation_icons.json')))['subjects']
    assert set(words['words'].values()) <= set(subject_classes())
    assert set(words['generic']) <= set(subject_classes())


def test_the_key_names_the_verb_and_the_object():
    assert operation_icon_key('backup', 'database') == 'operation.backup.database'
    assert operation_icon_key('set_max_connections', 'server') == 'operation.set.server.limit'
    assert operation_icon_key('attach-partition', 'table') == 'operation.attach.table.schema'
    assert operation_icon_key('anything', 'x-collection') == 'operation.other.x_collection'
    assert verb_class('') == 'other'


def test_most_operations_get_a_real_verb_not_the_catch_all():
    classes = [verb_class(o['operation_id']) for o in _operations()]
    assert classes.count('other') / len(classes) < 0.05


def test_a_subject_word_gives_the_subject_and_a_specific_word_beats_a_generic_one():
    assert subject_class('set_pragma_cache_size') == 'memory'
    assert subject_class('set_connection_config_enable_comments') == 'connection'
    assert subject_class('backup') == ''


def test_an_editor_action_word_that_is_a_verb_is_the_badge():
    assert verb_class('editor_apply_cancel') == 'cancel'
    assert verb_class('editor_apply_catalog') == 'edit'
    assert operation_icon_key('editor_export_cancel', 'database') == 'operation.cancel.database.upload'


def test_the_icons_are_mostly_distinct():
    keys = {}
    for o in _operations():
        keys.setdefault(operation_icon_key(o['operation_id'], o['resource_kind']), set()).add(o['operation_id'])
    ids = {i for v in keys.values() for i in v}
    assert len(keys) / len(ids) > 0.7


def test_every_postgresql_host_tool_has_a_glyph_of_its_own():
    subjects = json.load(open(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', 'operation_icons.json')))['subjects']
    host = {o['operation_id'] for o in _operations() if o['operation_id'].startswith('host_')}
    assert host and host <= set(subjects['overrides'])
    assert set(subjects['overrides']) <= {o['operation_id'] for o in _operations()}
    assert len({subject_class(i) for i in host}) == len(host)
    assert operation_icon_key('host_pg_rewind', 'server') == 'operation.host.server.tool_rewind'


def test_every_qualifier_class_has_a_glyph_and_every_glyph_a_class():
    source = open(JSX, encoding='utf-8').read()
    body = source.split('const QUALIFIER_GLYPHS = {', 1)[1].split('\n};', 1)[0]
    drawn = set(re.findall(r'^  ([a-z_]+): <', body, re.M))
    assert drawn == set(qualifier_classes())
    doc = json.load(open(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', 'operation_icons.json')))['qualifiers']
    assert set(doc['words'].values()) <= set(qualifier_classes())
    assert set(doc['operations'].values()) <= set(qualifier_classes())


def test_the_generated_qualifiers_are_current():
    import subprocess
    import sys
    script = os.path.join(os.path.dirname(__file__), '..', 'generate_operation_qualifiers.py')
    done = subprocess.run([sys.executable, script, '--check'], capture_output=True, text=True)
    assert done.returncode == 0, 'run tools/generate_operation_qualifiers.py'


def test_a_qualifier_is_marked_in_the_key_and_never_repeats_the_subject():
    assert qualifier_class('editor_apply_catalog') == 'catalog'
    assert operation_icon_key('editor_apply_catalog', 'database').endswith('.q_catalog')
    doc = json.load(open(os.path.join(ROOT, 'cdeadmin', 'ui_descriptors', 'operation_icons.json')))
    for operation_id, qualifier in doc['qualifiers']['operations'].items():
        assert qualifier != subject_class(operation_id)
