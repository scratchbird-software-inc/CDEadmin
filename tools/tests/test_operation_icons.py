"""Composed operation icons: every operation word has a verb class and every class has a drawn badge."""
import glob
import json
import os
import re

from pgadmin.cdeadmin.operation_icons import operation_icon_key, verb_class, verb_classes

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
    drawn = set(re.findall(r'^  ([a-z]+): <', body, re.M))
    assert drawn == set(verb_classes())


def test_the_key_names_the_verb_and_the_object():
    assert operation_icon_key('backup', 'database') == 'operation.backup.database'
    assert operation_icon_key('set_max_connections', 'server') == 'operation.set.server'
    assert operation_icon_key('attach-partition', 'table') == 'operation.attach.table'
    assert operation_icon_key('anything', 'x-collection') == 'operation.other.x_collection'
    assert verb_class('') == 'other'


def test_most_operations_get_a_real_verb_not_the_catch_all():
    classes = [verb_class(o['operation_id']) for o in _operations()]
    assert classes.count('other') / len(classes) < 0.05
