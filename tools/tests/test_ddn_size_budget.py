"""The size budget consumer patch changes exactly the verifier's gzip ceiling, in the capture only."""
import importlib.util
from pathlib import Path

import pytest

PATCH = Path(__file__).resolve().parents[1] / 'dependency_patches/ddn_size_budget.py'
LINES = """\
    ['ddn-viewer', 'viewer-entry', 'viewer', 2 * 1024 * 1024, 336 * 1024],
    ['ddn-visual-designer', 'designer-entry', 'designer', 3 * 1024 * 1024, 440 * 1024],
    ['ddn-verifier', 'verifier-entry', 'verifier', 1024 * 1024, 200 * 1024],
"""


def _patch():
    spec = importlib.util.spec_from_file_location('ddn_size_budget', PATCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _capture(tmp_path, text=LINES):
    script = tmp_path / 'tooling/workspace/ddn-distribution.mjs'
    script.parent.mkdir(parents=True)
    script.write_text(text, encoding='utf-8')
    return script


def test_only_the_verifier_ceiling_changes(tmp_path):
    script = _capture(tmp_path)
    _patch().apply(tmp_path)
    out = script.read_text(encoding='utf-8').splitlines()
    assert '336 * 1024]' in out[0] and '440 * 1024]' in out[1]
    assert "1024 * 1024, 208 * 1024]" in out[2] and '200 * 1024' not in out[2]


def test_a_changed_build_script_is_refused_not_guessed(tmp_path):
    _capture(tmp_path, LINES.replace('200 * 1024', '210 * 1024'))
    with pytest.raises(RuntimeError, match='review the size budget patch'):
        _patch().apply(tmp_path)
