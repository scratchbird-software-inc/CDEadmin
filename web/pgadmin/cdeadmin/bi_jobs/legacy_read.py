##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Reads the earlier BI module's questions and dashboards from the design store so they can be converted into a job."""

from __future__ import annotations

from typing import Any

from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_dashboard, ddn_to_question

from .errors import BIJobError


def read_legacy_designs(store: Any, project_id: str) -> list[dict]:
    """The project's question and dashboard designs (head versions) as ``{design_id, kind, name, model}``.

    A design the earlier module cannot read back is left out; the store is only read.
    """
    if not project_id:
        raise BIJobError('choose the project to convert', path='project_id')
    out = []
    for summary in store.list_designs(project_id=project_id, kind='question,dashboard'):
        full = store.get_design(summary['id'])
        parse = ddn_to_question if full['kind'] == 'question' else ddn_to_dashboard
        try:
            parsed = parse(full['version']['ddn_text'])
        except Exception:
            continue
        out.append({'design_id': full['id'], 'kind': full['kind'], 'name': full.get('title') or full.get('key') or full['id'],
                    'model': parsed.get(full['kind'], parsed)})
    return out
