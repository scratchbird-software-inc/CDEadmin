"""The size budget consumer patch changes exactly three gzip ceilings, in the capture only."""
import importlib.util
from pathlib import Path

import pytest

PATCH = Path(__file__).resolve().parents[1] / 'dependency_patches/ddn_size_budget.py'
LINES = """\
    ['ddn-viewer', 'viewer-entry', 'viewer', 2 * 1024 * 1024, 340 * 1024],
    ['ddn-visual-designer', 'designer-entry', 'designer', 3 * 1024 * 1024, 440 * 1024],
    ['ddn-verifier', 'verifier-entry', 'verifier', 1024 * 1024, 205 * 1024],
"""
MODULAR = 'const limits={startup:{viewer:[1560000,410000],designer:[1800000,486000],verifier:[1250000,282000]}};\n'


def _patch():
    spec = importlib.util.spec_from_file_location('ddn_size_budget', PATCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _capture(tmp_path, text=LINES):
    script = tmp_path / 'tooling/workspace/ddn-distribution.mjs'
    script.parent.mkdir(parents=True)
    script.write_text(text, encoding='utf-8')
    script.with_name('ddn-modular.mjs').write_text(MODULAR, encoding='utf-8')
    return script


def test_only_the_three_reviewed_ceilings_change(tmp_path):
    script = _capture(tmp_path)
    _patch().apply(tmp_path)
    out = script.read_text(encoding='utf-8').splitlines()
    assert '344 * 1024]' in out[0] and '440 * 1024]' in out[1]
    assert "1024 * 1024, 208 * 1024]" in out[2] and '205 * 1024' not in out[2]
    browser = script.with_name('ddn-modular.mjs').read_text(encoding='utf-8')
    assert browser == MODULAR.replace('282000', '286000')


def test_a_changed_build_script_is_refused_not_guessed(tmp_path):
    _capture(tmp_path, LINES.replace('205 * 1024', '210 * 1024'))
    with pytest.raises(RuntimeError, match='review the size budget patch'):
        _patch().apply(tmp_path)
