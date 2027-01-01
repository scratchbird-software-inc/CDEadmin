##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Streams board of the Data Developer (docs/DATA_DEVELOPER.md section 4, docs/UI_PATTERNS.md UI-D3): the person's own data-moving work grouped by what needs doing.

Everything here is read from the person's own activity journal, which records when a job ended (it holds no payload: no table, rule or value). So the board shows what has *ended*:
**Needs action** (failed, or an outcome Studio could not confirm: an unknown outcome is never shown as done and is never retried, DD-D17) and **Idle** (finished or cancelled). **Running**
is empty until a runner records a start; that is stated, not hidden. Pipelines, capture flows, deployments and replication links are added the same way when they exist.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

KINDS = ('job.masked_copy', 'job.test_data', 'job.import', 'job.export', 'job.transfer', 'job.pipeline', 'job.capture', 'job.deploy', 'job.replication')
LABELS = {'job.masked_copy': 'Masked copy', 'job.test_data': 'Test data', 'job.import': 'Import', 'job.export': 'Export', 'job.transfer': 'Transfer', 'job.pipeline': 'Pipeline',
          'job.capture': 'Change capture', 'job.deploy': 'Deploy', 'job.replication': 'Replication'}
NEEDS_ACTION = ('failed', 'unknown')
PER_GROUP = 25


def classify(entry: Mapping[str, Any]) -> str:
    return 'needs_action' if entry.get('outcome') in NEEDS_ACTION else 'idle'


def build_streams(entries: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """``{'needs_action': [...], 'running': [], 'idle': [...], 'counts': {...}}``, each item ``{id, kind, label, outcome, summary, at, duration_ms}``, newest first."""
    groups: dict[str, list[dict[str, Any]]] = {'needs_action': [], 'running': [], 'idle': []}
    for entry in entries:
        kind = str(entry.get('kind') or '')
        if kind not in LABELS:
            continue
        item = {'id': str(entry.get('id') or ''), 'kind': kind, 'label': LABELS[kind], 'outcome': entry.get('outcome'), 'summary': str(entry.get('summary') or ''),
                'at': str(entry.get('occurred_at') or ''), 'duration_ms': entry.get('duration_ms')}
        groups[classify(entry)].append(item)
    counts = {name: len(items) for name, items in groups.items()}
    return {**{name: items[:PER_GROUP] for name, items in groups.items()}, 'counts': counts,
            'running_note': 'A run is recorded when it ends, so nothing is shown as running yet.'}
