"""Engine-neutral alert rules and transitions, driven only by collector samples.

An engine contributes a ``Catalog``: the metrics it measures and how to read each
from one of its own collector samples. A metric is offered only when the engine's
collector already reports the value.
"""
import copy
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import re
import threading
import time
import uuid


@dataclass(frozen=True)
class Catalog:
    engine: str
    identity: object   # sample -> the value that changes when the source is a different instance
    metrics: dict      # id -> (label, unit, source, action)
    measure: object    # (metric, sample) -> evidence record


_CATALOGS = {}


def register(catalog):
    _CATALOGS[catalog.engine] = catalog
    return catalog


def catalog_for(engine):
    """The engine's catalog, or None when its collector reports nothing to alert on."""
    from . import alert_catalogs  # noqa: F401  (registers every engine; import is idempotent)
    return _CATALOGS.get(engine)


def all_metrics():
    catalog_for('mysql')
    return {key for item in _CATALOGS.values() for key in item.metrics}


def evidence_base(catalog, metric, sample):
    return {'metric': metric, 'scope': 'server', 'source': catalog.metrics[metric][2],
        'sample_id': sample.get('sample_id'), 'observed_at': sample.get('ended_at'),
        'source_epoch': sample.get('source_epoch'),
        'identity': catalog.identity(sample),
        'visibility': 'native-permission-and-instrumentation-scope',
        'value': None, 'status': 'unavailable', 'reason': 'native-observation-unavailable'}


def present(evidence, value, **extra):
    value = number(value)
    return {**evidence, **extra, 'value': format(value, 'f'), 'status': 'available', 'reason': None} if value is not None else evidence


def number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        return None
    try:
        if len(str(value)) > 100:
            return None
        result = Decimal(value)
        return result if result.is_finite() and result >= 0 and result <= Decimal('1e30') else None
    except InvalidOperation:
        return None


@dataclass(frozen=True)
class AlertRule:
    id: str
    metric: str
    threshold: str = '0'
    duration_seconds: int = 0
    missing: str = 'unknown'
    severity: str = 'warning'
    route_id: str = ''

    def __post_init__(self):
        if (not isinstance(self.id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', self.id) or
                self.metric not in all_metrics() or self.missing not in {'unknown', 'alert'} or
                self.severity not in {'warning', 'critical'} or type(self.duration_seconds) is not int or
                not 0 <= self.duration_seconds <= 86400 or not isinstance(self.route_id, str) or
                len(self.route_id) > 128 or number(self.threshold) is None):
            raise ValueError('Invalid alert rule')
        object.__setattr__(self, 'threshold', format(number(self.threshold), 'f'))


def rules(value):
    if not isinstance(value, (tuple, list)) or len(value) > 32:
        raise ValueError('Alerts require at most 32 rules')
    result = tuple(item if isinstance(item, AlertRule) else AlertRule(**item) for item in value)
    if len({item.id for item in result}) != len(result):
        raise ValueError('Duplicate alert rule identity')
    return result


class MetricAlerts:
    """One policy revision. Silence suppresses delivery, never changes evidence.

    Volatile state is bounded and follows the collector grant/lease. Transport
    attempts use the application's durable delivery service, not history storage.
    """
    def __init__(self, policy, submit, catalog, *, clock=time.monotonic):
        unknown = [rule.metric for rule in policy.alert_rules if rule.metric not in catalog.metrics]
        if unknown:
            raise ValueError('Metric is not measured by this engine: ' + unknown[0])
        self.policy, self.submit, self.clock, self.catalog = policy, submit, clock, catalog
        self.lock = threading.RLock()
        self.states = {rule.id: {'rule': asdict(rule), 'state': 'unknown', 'condition': 'unknown',
            'active': False, 'since': None, 'silenced_until': None, 'evidence': None} for rule in policy.alert_rules}
        self.events = deque(maxlen=100)
        self.epoch = None
        self.last_clock = None
        self.closed = False

    def snapshot(self):
        with self.lock:
            return copy.deepcopy({'storage': 'volatile-policy-lease', 'rules': list(self.states.values()),
                'events': list(self.events), 'automatic_retry': False, 'event_limit': 100})

    def _event(self, item, transition):
        event = {'event_id': str(uuid.uuid4()), 'rule_id': item['rule']['id'],
            'transition': transition, 'severity': item['rule']['severity'],
            'threshold': item['rule']['threshold'], 'duration_seconds': item['rule']['duration_seconds'],
            'evidence': copy.deepcopy(item['evidence']), 'created_at': datetime.now(timezone.utc).isoformat(),
            'action': self.catalog.metrics[item['rule']['metric']][3], 'delivery': {'state': 'not-configured'}}
        self.events.append(event)
        route = item['rule']['route_id']
        if item['silenced_until'] is not None:
            event['delivery'] = {'state': 'silenced'}
        elif route:
            event['delivery'] = {'state': 'queued'}
            self.submit(self, event, route)

    def observe(self, sample, *, maximum_gap_seconds=None):
        with self.lock:
            now = self.clock()
            epoch = (sample.get('source_epoch'), self.catalog.identity(sample))
            gap = self.policy.interval_seconds * 3 if maximum_gap_seconds is None else maximum_gap_seconds
            contiguous = self.last_clock is not None and 0 <= now - self.last_clock <= gap and epoch == self.epoch
            self.epoch, self.last_clock = epoch, now
            for rule in self.policy.alert_rules:
                item = self.states[rule.id]
                was_silenced = item['silenced_until'] is not None
                if was_silenced and now >= item['silenced_until']:
                    item['silenced_until'] = None
                evidence = self.catalog.measure(rule.metric, sample)
                item['evidence'] = evidence
                missing = evidence['status'] != 'available'
                condition = 'missing' if missing else 'threshold'
                # Missing data can have its own firing condition if admitted.
                breached = rule.missing == 'alert' if missing else number(evidence['value']) > number(rule.threshold)
                if not contiguous or item['condition'] != condition:
                    item['since'] = None
                item['condition'] = condition
                if missing and rule.missing == 'unknown':
                    item.update(state='unknown', since=None)
                elif not breached:
                    if item['active']:
                        item['active'] = False
                        self._event(item, 'resolved')
                    item.update(state='resolved', since=None)
                else:
                    if item['since'] is None:
                        item['since'] = now
                    firing = now - item['since'] >= rule.duration_seconds
                    item['state'] = 'firing' if firing else 'pending'
                    if firing and not item['active']:
                        item['active'] = True
                        self._event(item, 'firing')
                    elif firing and was_silenced and item['silenced_until'] is None:
                        self._event(item, 'firing-after-silence')
                if item['silenced_until'] is not None:
                    item['state'] = 'silenced'
                item['breach_seconds'] = max(0, now - item['since']) if item['since'] is not None else 0
                item['silence_remaining_seconds'] = max(0, item['silenced_until'] - now) if item['silenced_until'] is not None else 0
            return [{**copy.deepcopy(item), 'code': self.catalog.engine + '-' + item['rule']['metric'], 'action': self.catalog.metrics[item['rule']['metric']][3]}
                for item in self.states.values() if item['state'] in {'firing', 'silenced', 'unknown'}]

    def silence(self, rule_id, seconds):
        if type(seconds) is not int or not 0 <= seconds <= 86400 or rule_id not in self.states:
            raise ValueError('Invalid alert silence')
        with self.lock:
            item = self.states[rule_id]
            # Unsilencing is evaluated at the next collector observation.
            item['silenced_until'] = self.clock() + seconds
            item['state'] = 'silenced'
            return self.snapshot()

    def delivery_admitted(self, event):
        with self.lock:
            return not self.closed and self.states[event['rule_id']]['silenced_until'] is None

    def receipt(self, event, value):
        with self.lock:
            event['delivery'] = copy.deepcopy(value)

    def close(self):
        with self.lock:
            self.closed = True
