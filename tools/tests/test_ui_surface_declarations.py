"""SQL Editor surface declarations in language_profiles.json (SRF rules)."""
import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('validate_ui_descriptors', ROOT / 'tools/validate_ui_descriptors.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)
DOC = json.loads((ROOT / 'web/pgadmin/cdeadmin/ui_descriptors/language_profiles.json').read_text())


def test_declared_surfaces_validate():
    assert validator.validate_language_surfaces() == []


def test_every_surface_has_a_profile_and_the_six_beta_engines_are_declared():
    used = {p['surface'] for p in DOC['profiles'].values() if 'surface' in p}
    assert used == set(DOC['surfaces']) == {'firebird', 'mysql', 'mariadb', 'postgresql', 'sqlite', 'duckdb'}


def test_engine_name_in_a_command_label_is_rejected():
    doc = copy.deepcopy(DOC)
    doc['surfaces']['mysql']['commands'][0]['label'] = 'Run MySQL EXPLAIN ANALYZE…'
    assert any('names an engine' in e for e in validator.validate_language_surfaces(doc=doc))


def test_shortcut_in_a_command_label_is_rejected():
    doc = copy.deepcopy(DOC)
    doc['surfaces']['mysql']['commands'][0]['label'] = 'Run Analyze (F9)'
    assert any('carries a shortcut' in e for e in validator.validate_language_surfaces(doc=doc))


def test_unknown_command_unknown_capability_and_dangling_reference_are_rejected():
    doc = copy.deepcopy(DOC)
    doc['surfaces']['mysql']['commands'][0]['id'] = 'invented'
    doc['surfaces']['mysql']['capabilities'] = ['invented']
    doc['profiles']['mysql']['surface'] = 'missing'
    errors = validator.validate_language_surfaces(doc=doc)
    assert len(errors) >= 3
