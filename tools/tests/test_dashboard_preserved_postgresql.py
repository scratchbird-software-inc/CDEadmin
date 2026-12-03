"""A preserved (inherited-path) PostgreSQL registration is dashboarded through its inherited connection."""
from types import SimpleNamespace

import test_cdeadmin_relational_providers  # noqa: F401  (makes pgadmin importable)
from pgadmin.cdeadmin.workspace.object_dashboard_host import _resolve_engine_info


def _server(profile_id, verification_state=None):
    runtime = SimpleNamespace(verification_state=verification_state, verified_runtime_version='')
    endpoint = SimpleNamespace(profile_id=profile_id, routes=[], runtime_identity=runtime)
    return SimpleNamespace(endpoint_profile=endpoint, name='server')


def test_preserved_postgresql_registration_uses_the_legacy_connection():
    info = _resolve_engine_info(_server('postgresql-unverified-registration'), 'postgresql')
    assert info['workflow'] == 'legacy_pg'
    assert info['verified'] is False


def test_a_verified_provider_endpoint_still_uses_the_provider():
    info = _resolve_engine_info(_server('postgresql-native', 'verified'), 'postgresql')
    assert info['workflow'] == 'provider_endpoint'
    assert info['verified'] is True
