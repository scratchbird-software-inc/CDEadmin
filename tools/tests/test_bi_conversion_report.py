"""The conversion report is generated, deterministic and in step with the code (docs/ANALYTICS_MODULE.md P7)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))

import analytics_conversion_report as report  # noqa: E402


def test_the_report_is_deterministic_and_the_document_is_the_generated_report():
    text = report.build()
    assert text == report.build()
    assert report.OUT.read_text(encoding='utf-8') == text, 'docs/ANALYTICS_CONVERSION_REPORT.md is out of date: run tools/analytics_conversion_report.py --write'


def test_every_measured_question_converts_with_the_same_rows_and_the_report_says_so():
    text = report.build()
    assert '| converted | 13 |' in text and 'Rows compared and the same: **13 of 13**.' in text and 'DIFFERENT' not in text
    assert 'nothing is retired until this report is accepted' in text


def test_the_inventory_names_what_analytics_still_uses_so_it_is_moved_before_anything_is_deleted():
    used, retire, _sizes = report.python_inventory()
    assert {'access', 'embed_tokens', 'webhook', 'alert_models', 'embeds', 'models', 'sqltext'} <= set(used)
    assert {'TokenBuckets', 'EmbedDenied'} <= set(used['embeds']) and 'service' in retire and 'alerts' in retire
    ids, consumers, _legacy, surfaces = report.js_inventory()
    assert any(f.endswith('ProjectShell.jsx') for f in ids) and any(f.endswith('bootstrap.js') for f in consumers) and len(surfaces) == 3


def test_the_report_tool_deletes_nothing():
    src = (ROOT / 'tools/analytics_conversion_report.py').read_text(encoding='utf-8')
    for call in ('unlink(', 'rmtree(', 'os.remove(', '.rmdir('):
        assert call not in src
