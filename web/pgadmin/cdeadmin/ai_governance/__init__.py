##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The host's authority over what an AI may do (docs/AI_HOST_AUTHORITY_DESIGN.md).

Decisions about AI operations are made here, not in the page. This first part holds the
catalog of commands an AI may run and the authorization decision with its trace.
"""

from .authorization import (  # noqa: F401
    AUTHORIZATION_CHECKS, AIAuthorization, AIAuthorizationError, Authorities,
    DecisionLedger, DecisionLog, fail_closed_authorities,
)
from .catalog import Catalog, default_catalog  # noqa: F401
from .approvals import ApprovalFailure, ApprovalService, plan_hash  # noqa: F401
from .events import EventStore, StoredDecisionLog  # noqa: F401
from .plan_contract import ordered_plan_step_ids, validate_plan  # noqa: F401
from .plans import PlanLifecycle  # noqa: F401
from .vault import AIVault, CredentialError, KeyGrants, parse_reference  # noqa: F401
from .gateway import GatewayError, ModelGateway  # noqa: F401
from .providers import AIProviders, ai_policy  # noqa: F401
from .classification import classify  # noqa: F401
from .connectors import AdapterRegistry, ConnectorError, ConnectorService  # noqa: F401
from .connection_access import ConnectionAccess, ConnectionAccessError  # noqa: F401
from .database import DatabaseAdapter, DatabaseAdapterError, language_for  # noqa: F401
