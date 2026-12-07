##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""KPIs of a cube (docs/CUBES.md CB-MOD-09): a value, a target, a status rule and a trend.

A KPI is **declared** in the model and **evaluated** over numbers the ordinary cube query already returns (the value measure, the target measure and, for a trend, the same
value for the previous period), so it needs no SQL of its own and works on every engine the cube works on. The status rule is data, never code:

* ``direction``: ``higher_is_better`` or ``lower_is_better``.
* ``status``: ``{'good': g, 'warning': w}`` thresholds on the **attainment**, which is value / target when there is a target (a measure or a constant) and the value itself when
  there is none. With ``higher_is_better`` the status is good at or above ``g``, warning at or above ``w``, otherwise bad; with ``lower_is_better`` the comparison is
  reversed (good at or below ``g``, warning at or below ``w``, otherwise bad).
* ``trend``: ``{'tolerance': t}``: the change from the previous value is flat within ``t`` (a fraction of the previous value), otherwise up or down.

Null and zero rules (never a silent zero): a missing value or target, a zero or negative-infinity target when attainment needs a division, or a non-number gives ``unknown``
with the reason, and never a status that looks measured.
"""

from __future__ import annotations

import math
import re
from typing import Any, Mapping

DIRECTIONS = ('higher_is_better', 'lower_is_better')
TARGET_KINDS = ('measure', 'constant', 'none')
STATUSES = ('good', 'warning', 'bad', 'unknown')
TRENDS = ('up', 'down', 'flat', 'unknown')
MAX_KPIS = 128
_ID = re.compile(r'^[A-Za-z][A-Za-z0-9_-]{0,127}$')


class KpiError(ValueError):
    """A KPI declaration is not valid."""


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise KpiError('%s must be a finite number' % label)
    return float(value)


def validate_kpis(raw: Any, measure_ids, *, label: str = 'model.kpis') -> list[dict[str, Any]]:
    """The normalized list of KPIs, or ``KpiError`` naming what is wrong. ``measure_ids`` are the model's measure ids."""
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_KPIS:
        raise KpiError('%s must be a list of at most %d KPIs' % (label, MAX_KPIS))
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, Mapping):
            raise KpiError('a KPI must be an object')
        kid = item.get('id')
        if not isinstance(kid, str) or not _ID.match(kid):
            raise KpiError('kpi.id is not a valid identifier')
        if kid in seen:
            raise KpiError('kpi.id %s is used twice' % kid)
        seen.add(kid)
        name = item.get('name')
        if not isinstance(name, str) or not name.strip() or len(name) > 256 or '\n' in name:
            raise KpiError('kpi.name is one line of at most 256 characters')
        value_measure = item.get('value_measure')
        if value_measure not in measure_ids:
            raise KpiError('kpi.value_measure must be a measure of the model')
        target = item.get('target') or {'kind': 'none'}
        if not isinstance(target, Mapping) or target.get('kind') not in TARGET_KINDS:
            raise KpiError('kpi.target.kind is one of: %s' % ', '.join(TARGET_KINDS))
        if target['kind'] == 'measure':
            if target.get('measure') not in measure_ids:
                raise KpiError('kpi.target.measure must be a measure of the model')
            if target['measure'] == value_measure:
                raise KpiError('kpi.target.measure must differ from the value measure')
            target = {'kind': 'measure', 'measure': target['measure']}
        elif target['kind'] == 'constant':
            constant = _number(target.get('value'), 'kpi.target.value')
            if constant == 0:
                raise KpiError('kpi.target.value must not be zero (attainment divides by it)')
            target = {'kind': 'constant', 'value': constant}
        else:
            target = {'kind': 'none'}
        direction = item.get('direction', 'higher_is_better')
        if direction not in DIRECTIONS:
            raise KpiError('kpi.direction is one of: %s' % ', '.join(DIRECTIONS))
        status = item.get('status') or {}
        if not isinstance(status, Mapping) or set(status) - {'good', 'warning'}:
            raise KpiError('kpi.status holds good and warning thresholds')
        good, warning = _number(status.get('good'), 'kpi.status.good'), _number(status.get('warning'), 'kpi.status.warning')
        if (direction == 'higher_is_better' and warning > good) or (direction == 'lower_is_better' and warning < good):
            raise KpiError('kpi.status.warning must be on the bad side of kpi.status.good for this direction')
        trend = item.get('trend')
        if trend is not None:
            if not isinstance(trend, Mapping) or set(trend) - {'tolerance'}:
                raise KpiError('kpi.trend holds a tolerance')
            tolerance = _number(trend.get('tolerance', 0.0), 'kpi.trend.tolerance')
            if not 0 <= tolerance <= 1:
                raise KpiError('kpi.trend.tolerance is a fraction from 0 to 1')
            trend = {'tolerance': tolerance}
        unit = item.get('unit')
        if unit is not None and (not isinstance(unit, str) or len(unit) > 32):
            raise KpiError('kpi.unit is text of at most 32 characters')
        out.append({'id': kid, 'name': name.strip(), 'description': str(item.get('description') or '')[:2048], 'value_measure': value_measure, 'target': target,
                    'direction': direction, 'status': {'good': good, 'warning': warning}, 'trend': trend, 'unit': unit})
    return out


def kpi_measures(kpi: Mapping) -> list[str]:
    """The measures a query must return to evaluate this KPI (the value measure, then the target measure if there is one)."""
    out = [kpi['value_measure']]
    if kpi['target']['kind'] == 'measure':
        out.append(kpi['target']['measure'])
    return out


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def evaluate_kpi(kpi: Mapping, values: Mapping[str, Any], previous: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The KPI over the numbers a query returned: ``values`` maps measure id to value; ``previous`` is the same for the previous period (for the trend). Never raises for bad data:
    the result says ``unknown`` and why."""
    value = _as_number(values.get(kpi['value_measure']))
    target_def = kpi['target']
    if target_def['kind'] == 'measure':
        target = _as_number(values.get(target_def['measure']))
    elif target_def['kind'] == 'constant':
        target = target_def['value']
    else:
        target = None
    out: dict[str, Any] = {'id': kpi['id'], 'name': kpi['name'], 'value': value, 'target': target, 'attainment': None, 'status': 'unknown', 'trend': 'unknown', 'reason': None,
                           'unit': kpi.get('unit')}
    if value is None:
        out['reason'] = 'the value is missing'
        return out
    if target_def['kind'] != 'none':
        if target is None:
            out['reason'] = 'the target is missing'
            return out
        if target == 0:
            out['reason'] = 'the target is zero, so attainment cannot be worked out'
            return out
        attainment = value / target
    else:
        attainment = value
    out['attainment'] = attainment
    good, warning = kpi['status']['good'], kpi['status']['warning']
    if kpi['direction'] == 'higher_is_better':
        out['status'] = 'good' if attainment >= good else 'warning' if attainment >= warning else 'bad'
    else:
        out['status'] = 'good' if attainment <= good else 'warning' if attainment <= warning else 'bad'
    if kpi.get('trend') is not None and previous is not None:
        before = _as_number(previous.get(kpi['value_measure']))
        if before is None:
            out['trend'] = 'unknown'
        elif before == 0:
            out['trend'] = 'flat' if value == 0 else ('up' if value > 0 else 'down')
        else:
            change = (value - before) / abs(before)
            out['trend'] = 'flat' if abs(change) <= kpi['trend']['tolerance'] else ('up' if change > 0 else 'down')
    return out


def evaluate_kpis(kpis: list[Mapping], values: Mapping[str, Any], previous: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    return [evaluate_kpi(k, values, previous) for k in kpis]
