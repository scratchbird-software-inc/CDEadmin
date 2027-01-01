##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The ``cdeadmin_capability`` connector on the host: a read-only tool catalog, nothing more.

The page's adapter exposed the browser's command registry. The host's version lists only the commands a host route
enforces for an AI (``Catalog.eligible_ids``), which is empty until a route is built for one, and it executes nothing: a
catalog is all it can return. (Owner decision 3: browser-only commands are not listed.)
"""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta, timezone
from typing import Any

from .catalog import Catalog


class CapabilityAdapter:
    def __init__(self, catalog: Catalog, *, profile: dict[str, Any], connector_owner: str):
        self._catalog, self._profile, self._owner = catalog, profile, connector_owner
        self._closed = False
        self._sequence = itertools.count(1)

    def _listing(self) -> list[dict[str, Any]]:
        rows = []
        for command_id in self._catalog.eligible_ids():
            entry, _why = self._catalog.resolve(command_id)
            rows.append({'id': entry['id'], 'riskClass': entry['risk'], 'exposure': entry['exposure'],
                         'moduleId': entry['moduleId']})
        return rows

    def describe(self):
        return {'connectorClass': 'cdeadmin_capability', 'implementation': 'ScratchBird Studio host command catalog', 'version': '1.0.0'}

    def validate_configuration(self, profile):
        return {'valid': True, 'errors': []}

    def authenticate_or_resolve_identity(self, *, profile, credential, connector_owner):
        return {'principalId': profile['principalBinding'], 'sessionId': '%s:capability' % connector_owner,
                'borrowedInteractiveSession': False}

    def discover_capabilities(self):
        return {'snapshotRef': 'cdeadmin-command-catalog:host:v1', 'toolCatalog': True,
                'commandExecutionAuthority': 'host routes', 'commandCount': len(self._listing())}

    def test(self, destructive=False):
        return {'success': not self._closed, 'category': 'transport' if self._closed else 'ok',
                'message': 'Connector is closed.' if self._closed else 'The host command catalog is available.'}

    def prepare(self, operation):
        return {'preparedId': 'capability-%d' % next(self._sequence), 'sideEffects': False, 'operationKind': 'metadata_read',
                'connectorSnapshot': {}, 'canonicalResourceRefs': [], 'accessSurfaceRefs': [], 'normalizedArguments': {},
                'nativeCompiledArtifact': None, 'riskClass': 'R0', 'estimatedEffects': [], 'budgets': {},
                'validation': [{'passed': True}],
                'expiresAt': (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat(), 'catalog': self._listing()}

    def execute(self, prepared, approval=None):
        return {'status': 'success', 'result': {'catalog': prepared['catalog']}, 'diagnostics': [], 'resourceRefs': [],
                'assetRefs': [], 'taskRefs': [], 'nextAllowedActions': [], 'auditRef': None}

    def cancel(self, reference):
        return {'cancelled': False}

    def health(self):
        return {'dimensions': {name: 'ready' for name in ('transport', 'authentication', 'authorization',
                                                          'capability_discovery', 'version_compatibility', 'task_execution')}}

    def close(self):
        self._closed = True
