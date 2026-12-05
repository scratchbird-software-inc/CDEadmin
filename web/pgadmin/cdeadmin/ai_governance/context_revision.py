##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The plan's context revision (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md, owner decision 4 and the clarification of 4
December 2026): **the connection's own verification generation.**

A plan is written against the connections its steps use. Its ``baseContextRevision`` is a digest of the verification
generation of each of those connections. While every connection is still verified at the generation the plan was written
against, nothing the plan assumed about what it reaches has changed; if a connection is re-registered, its runtime
changes, or it stops being verified, the generation moves (or there is none) and the plan is stale.

This says "the connection is the same one, verified", which is what the Data Manager can vouch for. It does **not** say the
database's schema is unchanged: a table dropped behind the connection's back does not move it.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable

from .common import GovernanceError

PREFIX = 'context:'


def endpoint_generation(user_id, connection_id: str) -> str:
    """The generation of one of the user's verified connections. An unknown or unverified one has none."""
    from pgadmin.model import EndpointProfile
    endpoint = EndpointProfile.query.filter_by(id=str(connection_id or ''), user_id=user_id).first()
    if endpoint is None:
        raise GovernanceError('The connection is not one of this user\'s.')
    runtime = getattr(endpoint, 'runtime_identity', None)
    if runtime is None or getattr(runtime, 'verification_state', None) != 'verified':
        raise GovernanceError('The connection is not verified.')
    generation = endpoint.profile_generation or endpoint.cache_namespace
    if not generation:
        raise GovernanceError('The connection has no generation.')
    return str(generation)


class ContextRevisions:
    def __init__(self, generation_for: Callable[[Any, str], str] = endpoint_generation):
        self._generation_for = generation_for

    def revision(self, user_id, connection_ids) -> str:
        """``context:<digest>`` over the sorted ``connection=generation`` pairs. A connection with no generation raises."""
        pairs = sorted('%s=%s' % (cid, self._generation_for(user_id, cid)) for cid in set(connection_ids))
        if not pairs:
            raise GovernanceError('A plan with no connection has no context revision.')
        return PREFIX + hashlib.sha256('\n'.join(pairs).encode('utf-8')).hexdigest()[:24]


def plan_connection_ids(plan: dict[str, Any], connector_profile_for: Callable[[str], dict[str, Any]]) -> list[str]:
    """The Data Manager connections a plan's steps use, through their connector profiles."""
    connectors = sorted({step['connectorRef'] for step in plan['steps'] if step.get('connectorRef')})
    return sorted({connector_profile_for(connector)['connectionProfileRef'] for connector in connectors})
