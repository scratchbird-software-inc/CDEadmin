"""A monitoring dashboard imported as static metric cards (docs/ANALYTICS_MODULE.md AN-DASH-11, AN-DASH-13)."""
import pytest

from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.monitoring_import import monitoring_dashboard, read_observations


def row(*cells):
    return '                item\n' + ''.join(f'                    item "{c}"\n' for c in cells)


def document(rows):
    head = ('version ddn-next-1\n// ScratchBird Studio mapping: scratchrobin.firebird.monitoring\n\n'
            'source "metric_feed" as "host"\n    with\n        id "metric_feed"\n\n'
            'data "observations"\n    with\n        id "observations"\n        columns\n'
            + ''.join(f'            item\n                id "{c}"\n                type "text"\n' for c in ('id', 'panel', 'measure', 'value', 'unit', 'rate'))
            + '        rows\n')
    return head + ''.join(rows) + '\nview "dashboard" as "dashboard.board@1"\n    with\n        id "dashboard"\n'


DOC = document([row('s0', 'status', 'Collection', 'collecting', '', ''), row('s1', 'status', 'Observed at', '2026-12-02T10:00:00Z', 'UTC', ''),
                row('d0', 'database', 'Database', 'sales.fdb', '', ''), row('d1', 'database', 'Page size (bytes)', '8192', 'bytes', ''),
                row('d2', 'database', 'Owner', '', '', ''), row('a0', 'attachments', 'Visible total', '7', 'attachments', '')])


def test_the_observations_block_is_read_by_column():
    rows = read_observations(DOC)
    assert [(r['panel'], r['measure'], r['value'], r['unit']) for r in rows][:2] == [('status', 'Collection', 'collecting', ''), ('status', 'Observed at', '2026-12-02T10:00:00Z', 'UTC')]
    assert len(rows) == 6
    with pytest.raises(BIJobError, match='no observations block'):
        read_observations('version ddn-next-1\n')


def test_each_measure_with_a_value_becomes_a_static_metric_card_under_a_heading_and_empty_ones_are_left_out():
    plan = monitoring_dashboard(DOC, 'Sales database')
    metrics = [(c['title'], c['value'], c['unit'], c['as_of']) for c in plan['cards'] if c['kind'] == 'metric']
    assert ('Page size (bytes)', '8192', 'bytes', '2026-12-02T10:00:00Z') in metrics and ('Visible total', '7', 'attachments', '2026-12-02T10:00:00Z') in metrics
    assert not any(m[0] == 'Owner' for m in metrics)                                          # no value: left out, never shown as zero
    assert [c['text'] for c in plan['cards'] if c['kind'] == 'text'] == ['### status', '### database', '### attachments']
    assert any('Owner' not in r and '1 measure(s) of database had no value' in r for r in plan['report'])
    board = normalize_dashboard({'name': plan['name'], 'cards': plan['cards']}, [])            # a dashboard of cards alone is a dashboard
    assert board['displays'] == [] and all(c['static'] for c in board['cards'] if c['kind'] == 'metric')
    assert 'binding' not in str(board).lower() and 'collector' not in str(board).lower()       # nothing live, no collector binding
    with pytest.raises(BIJobError, match='no measure with a value'):
        monitoring_dashboard(document([row('x', 'p', 'm', '', '', '')]), 'T')
