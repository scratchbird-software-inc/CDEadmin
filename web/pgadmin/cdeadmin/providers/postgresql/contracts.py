"""Identity and executable-task boundary for native PostgreSQL contracts."""
from dataclasses import dataclass

from .native_admin import POSTGRESQL_ADMIN_OPERATIONS,POSTGRESQL_NATIVE_FORM_KINDS


@dataclass(frozen=True)
class PostgreSQLContractProfile:
    provider_id:str='org.pgadmin.postgresql'
    profile_id:str='postgresql-native'
    engine_id:str='postgresql'
    exact_version:str='18.3'
    language_profile:str='postgresql-sql'
    dialect_contract_file:str='postgresql_dialect_18_3.json'
    metrics_contract_file:str='postgresql_metrics_18_3.json'


PROFILE=PostgreSQLContractProfile()


#: Provider-native tasks added after the 18.3 proof run and not yet proved by
#: it (parser and execution proofs on a live 18.3 server, see
#: tools/cdeadmin_postgresql_batch6_proofs.py). They are excluded here so the
#: contract keeps claiming only what it proved; requalify, then remove the
#: entry. G-2, 2026-12-15: the inherited foreign-table node's TRUNCATE and
#: trigger toggles. G-5, 2026-12-22: a cast's comment edit (COMMENT ON CAST).
UNQUALIFIED_TASKS = frozenset({
    'postgresql.cast.alter',
    'postgresql.foreign-table.truncate',
    'postgresql.foreign-table.enable-triggers',
    'postgresql.foreign-table.disable-triggers',
})


def dialect_task_ids():
    # Preserved pgAdmin HTTP/form workflows retain their own qualification.
    # This contract covers the exact executable provider-native SQL compiler set.
    from .preserved_surface import adapt_catalog
    return tuple(sorted(
        f"postgresql.{obj['resource_kind']}.{operation['operation_id']}"
        for obj in adapt_catalog({'objects': []})['objects']
        for operation in obj['operations']
        if operation.get('execution_route') == 'provider-native'
        and f"postgresql.{obj['resource_kind']}.{operation['operation_id']}"
        not in UNQUALIFIED_TASKS
    ))
