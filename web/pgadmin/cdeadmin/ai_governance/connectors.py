##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The connector service on the host (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.3).

A port of the page's ``AIConnectorService``: a record per connector, the state machine, six (seven for a database
class) health dimensions, and ``prepare`` then ``execute``. What the host changes:

* The adapter contract is a Python class, and **the host's own adapters are the only ones that exist**. The page had
  one adapter (the browser's command registry); a database adapter does not exist anywhere yet (4c, second part).
* A prepared operation is **single use, bound to the connector's revision, and expires**; the page checked the first
  two, the host also refuses an expired one at execution.
* Enabling a connector fails closed unless a **dedicated principal and session** were authenticated: the identity must be
  the profile's principal, have a session, and not be a borrowed interactive one.
* A forced reauthorization (an emergency stop, a revoked credential) closes every adapter, forgets every prepared
  operation and identity, and leaves the connector in ``reauthorization_required``; it must be enabled again.
* Shared state: each record has its own lock and the service has one for its table, because the interpreter is
  free-threaded and a connector's calls can be slow.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .common import GovernanceError, no_raw_secrets, plain_object, platform_value

_SPEC = (Path(__file__).resolve().parents[2] / 'static' / 'js' / 'cdeadmin_ui' / 'specifications' / 'ai_discovery_zero_grey'
         / 'machine' / 'operations')


def _load(name: str):
    return json.loads((_SPEC / name).read_text(encoding='utf-8'))


STATES = tuple(_load('state-machines.json')['ai_connector'])
CLASSES = tuple(item['id'] for item in _load('ai-connector-types.json')['types'])
DATABASE_CLASSES = frozenset(('database_provider', 'scratchbird_sbsql', 'scratchbird_compatibility'))
USABLE = ('ready', 'degraded')
HEALTH_DIMENSIONS = ('transport', 'authentication', 'authorization', 'capability_discovery', 'version_compatibility',
                     'task_execution')
ADAPTER_METHODS = ('describe', 'validate_configuration', 'authenticate_or_resolve_identity', 'discover_capabilities', 'test',
                   'prepare', 'execute', 'cancel', 'health', 'close')


class ConnectorError(GovernanceError):
    """A connector cannot do what was asked; the message says why and never holds a credential."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(text: str) -> datetime:
    return datetime.fromisoformat(str(text).replace('Z', '+00:00')).astimezone(timezone.utc)


class AdapterRegistry:
    """The adapters installed on the host, one per connector class."""

    def __init__(self):
        self._definitions: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def register(self, connector_class: str, version: str, factory: Callable[..., Any]) -> Callable[[], None]:
        if connector_class not in CLASSES:
            raise ConnectorError('Unknown AI connector class: %s' % connector_class)
        if not callable(factory):
            raise ConnectorError('An AI connector adapter factory is required.')
        with self._lock:
            if connector_class in self._definitions:
                raise ConnectorError('AI connector adapter already registered: %s' % connector_class)
            self._definitions[connector_class] = {'version': platform_value(version, 'AI connector adapter version'),
                                                  'factory': factory}

        def remove() -> None:
            with self._lock:
                self._definitions.pop(connector_class, None)
        return remove

    def has(self, connector_class: str) -> bool:
        with self._lock:
            return connector_class in self._definitions

    def classes(self) -> list[str]:
        with self._lock:
            return sorted(self._definitions)

    def create(self, profile: dict[str, Any], user_id=None):
        """An adapter for the profile. ``user_id`` goes only to a factory that asks for it (the database adapter does)."""
        import inspect
        with self._lock:
            definition = self._definitions.get(profile['connectorClass'])
        if definition is None:
            return None
        arguments = {'profile': profile, 'connector_owner': 'ai-connector:%s' % profile['connectorId']}
        parameters = inspect.signature(definition['factory']).parameters
        if 'user_id' in parameters or any(p.kind is p.VAR_KEYWORD for p in parameters.values()):
            arguments['user_id'] = user_id
        adapter = definition['factory'](**arguments)
        missing = [name for name in ADAPTER_METHODS if not callable(getattr(adapter, name, None))]
        if missing:
            raise ConnectorError('AI connector adapter %s requires %s().' % (profile['connectorClass'], missing[0]))
        return adapter, definition['version']


def _safe(value: Any, label: str) -> None:
    if value is not None:
        plain_object(value, 'AI connector %s' % label)
        no_raw_secrets(value, 'AI connector %s' % label)


class _Record:
    def __init__(self, profile: dict[str, Any]):
        self.profile = dict(profile)
        self.revision = 1
        self.state = 'unconfigured' if profile['enabled'] else 'disabled'
        self.profile['state'] = self.state
        self.adapter: Any = None
        self.descriptor = self.identity = self.capabilities = self.health = None
        self.diagnostics: list[str] = []
        self.prepared: dict[str, dict[str, Any]] = {}
        self.lock = threading.RLock()

    def view(self) -> dict[str, Any]:
        return {'profile': dict(self.profile), 'revision': self.revision, 'state': self.state,
                'descriptor': self.descriptor, 'identity': self.identity, 'capabilities': self.capabilities,
                'health': self.health, 'diagnostics': list(self.diagnostics), 'preparedCount': len(self.prepared)}


class ConnectorService:
    def __init__(self, adapters: AdapterRegistry, vault=None, *, clock: Callable[[], datetime] = _now):
        self.adapters, self._vault, self._clock = adapters, vault, clock
        self._records: dict[str, _Record] = {}
        self._lock = threading.Lock()

    # -- records ------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _validated(profile) -> dict[str, Any]:
        from pgadmin.cdeadmin.workspace.ai_interface_assets import AIInterfaceAssetValidationError, validate_ai_interface_asset
        asset = 'cdeadmin.ai_interface.connector_profile.v1'
        try:
            return dict(validate_ai_interface_asset(asset, asset, 1, plain_object(profile, 'AI connector profile')))
        except (AIInterfaceAssetValidationError, GovernanceError) as error:
            raise ConnectorError('AI connector profile is invalid: %s' % str(error).rstrip('.') + '.') from error

    def ensure(self, profile) -> dict[str, Any]:
        """The record for a stored profile, created on first use (state ``unconfigured`` or ``disabled`` after a restart)."""
        checked = self._validated(profile)
        with self._lock:
            record = self._records.get(checked['connectorId'])
            if record is None:
                record = self._records[checked['connectorId']] = _Record(checked)
            return record.view()

    def _record(self, connector_id: str) -> _Record:
        with self._lock:
            record = self._records.get(str(connector_id))
        if record is None:
            raise ConnectorError('Unknown AI connector: %s' % connector_id)
        return record

    def get(self, connector_id: str) -> dict[str, Any]:
        return self._record(connector_id).view()

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            records = list(self._records.values())
        return sorted((r.view() for r in records), key=lambda v: v['profile']['name'])

    # -- the state machine --------------------------------------------------------------------------------------------------
    def _close(self, record: _Record) -> None:
        adapter, record.adapter = record.adapter, None
        if adapter is not None:
            adapter.close()

    def _set(self, record: _Record, state: str, message: str | None = None) -> dict[str, Any]:
        record.state = record.profile['state'] = state
        if message:
            record.diagnostics.append(str(message))
        return record.view()

    def _fail_closed(self, record: _Record, state: str, message: str) -> dict[str, Any]:
        try:
            self._close(record)
        finally:
            record.identity = None
            record.prepared.clear()
        return self._set(record, state, message)

    def enable(self, connector_id: str, *, user_id=None, holder=None, interactive_session_id=None) -> dict[str, Any]:
        record = self._record(connector_id)
        with record.lock:
            if record.state == 'revoked':
                raise ConnectorError('A revoked connector cannot be enabled.')
            self._close(record)
            record.prepared.clear()
            record.profile['enabled'] = True
            self._set(record, 'validating')
            record.diagnostics = []
            created = self.adapters.create(record.profile, user_id=user_id)
            if created is None:
                return self._set(record, 'unconfigured', 'No %s adapter is installed.' % record.profile['connectorClass'])
            record.adapter, version = created
            try:
                config = record.adapter.validate_configuration(dict(record.profile))
                _safe(config, 'configuration')
                if config.get('valid') is not True:
                    return self._fail_closed(record, 'error', ' '.join(config.get('errors') or ()) or 'Invalid configuration.')
                identity = self._authenticate(record, user_id, holder)
                _safe(identity, 'identity')
                if (identity.get('principalId') != record.profile['principalBinding'] or not identity.get('sessionId')
                        or identity.get('borrowedInteractiveSession') is True
                        or (interactive_session_id and identity.get('sessionId') == interactive_session_id)):
                    return self._fail_closed(record, 'permission_failed', 'Dedicated AI principal/session was not authenticated.')
                descriptor = record.adapter.describe()
                capabilities = record.adapter.discover_capabilities()
                test = record.adapter.test(destructive=False)
                for item in (descriptor, capabilities, test):
                    _safe(item, 'validation result')
                if test.get('success') is not True:
                    return self._fail_closed(record, 'version_incompatible' if test.get('category') == 'version' else 'unreachable',
                                             test.get('message') or 'Connector test failed.')
                record.descriptor = {**descriptor, 'adapterVersion': version}
                record.identity = dict(identity)
                record.capabilities = dict(capabilities)
                record.health = self._health(record)
                return self._set(record, 'ready' if record.health['ready'] else 'degraded')
            except Exception as error:  # noqa: BLE001 - whatever the adapter raised, the connector fails closed
                return self._fail_closed(record, 'error', '%s' % (error if isinstance(error, GovernanceError)
                                                                  else type(error).__name__))

    def update(self, profile, *, user_id=None, holder=None) -> dict[str, Any]:
        """Replace a connector's stored profile: its adapter closes, its revision goes up, what was prepared is void, and it is
        enabled again only if the new profile is enabled. A revoked connector is not updated."""
        checked = self._validated(profile)
        record = self._record(checked['connectorId'])
        with record.lock:
            if record.state == 'revoked':
                raise ConnectorError('A revoked connector cannot be updated.')
            self._close(record)
            record.profile = dict(checked)
            record.revision += 1
            record.descriptor = record.identity = record.capabilities = record.health = None
            record.diagnostics = []
            record.prepared.clear()
            self._set(record, 'unconfigured' if checked['enabled'] else 'disabled')
        return self.enable(checked['connectorId'], user_id=user_id, holder=holder) if checked['enabled'] else record.view()

    def test(self, connector_id: str, *, user_id=None, holder=None) -> dict[str, Any]:
        """Enable to find out whether it works; a connector that was not enabled is closed and left disabled again."""
        record = self._record(connector_id)
        was_enabled = bool(record.profile['enabled'])
        result = self.enable(connector_id, user_id=user_id, holder=holder)
        if was_enabled:
            return {**result, 'testResult': result}
        with record.lock:
            self._close(record)
            record.profile['enabled'] = False
            record.identity = None
            record.prepared.clear()
            self._set(record, 'disabled')
            return {**record.view(), 'testResult': result}

    def _authenticate(self, record: _Record, user_id, holder) -> dict[str, Any]:
        reference = record.profile.get('credentialRef')
        if not reference:
            return record.adapter.authenticate_or_resolve_identity(
                profile=dict(record.profile), credential=None, connector_owner='ai-connector:%s' % record.profile['connectorId'])
        if self._vault is None:
            raise ConnectorError('No credential store is available to this connector.')
        lease = self._vault.resolve(reference, user_id=user_id, purpose='ai_connector', holder=holder)
        try:
            return lease.use(lambda view: record.adapter.authenticate_or_resolve_identity(
                profile=dict(record.profile), credential=view,
                connector_owner='ai-connector:%s' % record.profile['connectorId']))
        finally:
            lease.close()

    def disable(self, connector_id: str) -> dict[str, Any]:
        record = self._record(connector_id)
        with record.lock:
            self._close(record)
            record.profile['enabled'] = False
            record.identity = None
            record.prepared.clear()
            return self._set(record, 'disabled')

    def revoke(self, connector_id: str) -> dict[str, Any]:
        record = self._record(connector_id)
        with record.lock:
            self._close(record)
            record.profile['enabled'] = False
            record.identity = record.capabilities = None
            record.prepared.clear()
            return self._set(record, 'revoked')

    def require_reauthorization(self) -> list[str]:
        """An emergency stop or a revoked credential: every adapter closes and every connector must be enabled again."""
        with self._lock:
            records = list(self._records.values())
        changed = []
        for record in records:
            with record.lock:
                if record.state in ('revoked', 'disabled', 'unconfigured', 'reauthorization_required'):
                    continue
                self._close(record)
                record.identity = None
                record.prepared.clear()
                self._set(record, 'reauthorization_required')
                changed.append(record.profile['connectorId'])
        return sorted(changed)

    def close_all(self) -> None:
        with self._lock:
            records = list(self._records.values())
        for record in records:
            with record.lock:
                self._close(record)
                record.prepared.clear()

    def _health(self, record: _Record) -> dict[str, Any]:
        value = record.adapter.health()
        _safe(value, 'health')
        dimensions = dict(plain_object(value.get('dimensions'), 'AI connector health dimensions'))
        required = list(HEALTH_DIMENSIONS) + (['database_session_pool'] if record.profile['connectorClass'] in DATABASE_CLASSES
                                              else [])
        ready = all(dimensions.get(name) == 'ready' for name in required)
        return {'state': 'ready' if ready else 'degraded', 'ready': ready, 'dimensions': dimensions,
                'checkedAt': self._clock().strftime('%Y-%m-%dT%H:%M:%S.%fZ')}

    def health(self, connector_id: str) -> dict[str, Any]:
        record = self._record(connector_id)
        with record.lock:
            if record.adapter is None:
                return {'state': record.state, 'ready': False, 'dimensions': {},
                        'checkedAt': self._clock().strftime('%Y-%m-%dT%H:%M:%S.%fZ')}
            record.health = self._health(record)
            if record.state in USABLE:
                self._set(record, 'ready' if record.health['ready'] else 'degraded')
            return record.health

    def refresh_capabilities(self, connector_id: str) -> dict[str, Any]:
        record = self._usable(connector_id)
        with record.lock:
            try:
                capabilities = record.adapter.discover_capabilities()
                _safe(capabilities, 'capabilities')
                record.capabilities = dict(capabilities)
                record.revision += 1
                record.prepared.clear()                    # a changed catalogue voids what was prepared against the old one
                if capabilities.get('snapshotRef'):
                    record.profile['capabilitySnapshotRef'] = platform_value(capabilities['snapshotRef'], 'AI capability snapshot')
                record.health = self._health(record)
                return self._set(record, 'ready' if record.health['ready'] else 'degraded')
            except Exception as error:  # noqa: BLE001
                record.prepared.clear()
                return self._set(record, 'degraded', str(error) if isinstance(error, GovernanceError) else type(error).__name__)

    def _usable(self, connector_id: str) -> _Record:
        record = self._record(connector_id)
        if record.state not in USABLE or record.adapter is None:
            raise ConnectorError('AI connector %s is not usable (%s).' % (connector_id, record.state))
        return record

    # -- prepare, execute, cancel -------------------------------------------------------------------------------------------
    def prepare(self, connector_id: str, operation: dict[str, Any]) -> dict[str, Any]:
        """A side-effect-free preparation, held for one execution, until it expires, or until the connector changes."""
        record = self._usable(connector_id)
        plain_object(operation, 'AI operation')
        no_raw_secrets(operation, 'AI operation')
        with record.lock:
            result = record.adapter.prepare({**operation, 'connectorRevision': record.revision})
            _safe(result, 'prepared operation')
            if not result.get('preparedId') or result.get('sideEffects') is True:
                raise ConnectorError('A prepared operation must be identified and side-effect free.')
            prepared = {**result, 'connectorId': connector_id, 'connectorRevision': record.revision,
                        'preparedAt': self._clock().strftime('%Y-%m-%dT%H:%M:%S.%fZ')}
            record.prepared[prepared['preparedId']] = prepared
            return dict(prepared)

    def execute(self, connector_id: str, prepared_id: str, approval=None) -> dict[str, Any]:
        """Run a prepared operation once. A second call, a stale revision or an expired preparation is refused."""
        record = self._usable(connector_id)
        with record.lock:
            prepared = record.prepared.pop(str(prepared_id), None)          # taken first: it can never run twice
            if prepared is None:
                raise ConnectorError('Unknown prepared operation: %s' % prepared_id)
            if prepared['connectorRevision'] != record.revision:
                raise ConnectorError('The prepared operation is stale: the connector changed after it was prepared.')
            expires = prepared.get('expiresAt')
            if expires and _when(expires) < self._clock():
                raise ConnectorError('The prepared operation has expired.')
            if approval is not None:
                _safe(approval if isinstance(approval, dict) else {'invalid': True}, 'approval evidence')
                if not isinstance(approval, dict):
                    raise ConnectorError('Approval evidence is an object.')
            result = record.adapter.execute(prepared, approval)
            _safe(result, 'execution result')
            return dict(result)

    def cancel(self, connector_id: str, reference: str) -> dict[str, Any]:
        record = self._usable(connector_id)
        result = record.adapter.cancel(platform_value(reference, 'AI operation reference'))
        _safe(result if isinstance(result, dict) else None, 'cancellation result')
        return result if isinstance(result, dict) else {'cancelled': bool(result)}
