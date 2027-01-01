##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Endpoint registration verification and protected-column resolution.

Database-session commits in this module persist pgAdmin configuration only.
They do not represent, infer, or publish target-engine transaction finality.
"""

from __future__ import annotations

import json
import threading
import uuid
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from functools import wraps

from pgadmin.cdeadmin.core import EndpointContext, ProviderReleaseError, ProviderRegistry
from pgadmin.cdeadmin.navigator import server_display_name
from pgadmin.cdeadmin.security import SecretAccessError, SecretReference
from pgadmin.cdeadmin.security import (
    credential_from_protected_value,
    encode_credential_bundle,
    redact_text,
)

from .profiles import (
    EndpointRegistrationError,
    active_secret_fields,
    registration_profile,
    provider_route_options,
)
from .routing import RouteHealthRegistry, RouteSelectionError
from .firebird_registration import secret_model, secret_models
from .credential_storage import (
    encrypted_credentials, protected_configuration_write,
)


APP_EXTENSION_KEY = 'cdeadmin_endpoint_service'
RESOLVER_ID = 'cdeadmin.protected-column'


def _form_field_is_visible(field, form, data):
    """Evaluate provider form conditions using submitted/default values."""
    fields = {item['field_id']: item for item in form['fields']}

    def matches(condition):
        if not isinstance(condition, dict):
            raise EndpointRegistrationError(
                'provider form condition is invalid')
        if 'all' in condition:
            children = condition['all']
            if not isinstance(children, list) or not children:
                raise EndpointRegistrationError(
                    'provider form condition is invalid')
            return all(matches(child) for child in children)
        dependency = fields.get(condition.get('field_id'))
        if dependency is None:
            raise EndpointRegistrationError(
                'provider form condition field is unavailable')
        actual = data.get(dependency['field_id'], dependency.get('default'))

        def same(expected):
            return (isinstance(actual, bool) == isinstance(expected, bool)
                    and actual == expected)

        if 'equals' in condition:
            return same(condition['equals'])
        if isinstance(condition.get('in'), list):
            return any(same(value) for value in condition['in'])
        raise EndpointRegistrationError('provider form condition is invalid')

    return 'visible_when' not in field or matches(field['visible_when'])


def _validate_firebird_auth_selection(profile, values):
    identity = profile.get('profile_id') or profile.get(
        'form_contract', {}).get('profile_id')
    if identity != 'firebird-native':
        return
    from pgadmin.cdeadmin.providers.firebird.authentication import (
        validate_authentication_plugins,
    )
    from pgadmin.cdeadmin.providers.firebird.service_connection import (
        security_context,
    )
    from pgadmin.cdeadmin.providers.firebird.config_text import (
        validate_config_selection,
    )
    from pgadmin.cdeadmin.sdk.relational import RelationalClientError
    try:
        validate_authentication_plugins(values)
        security_context(values.get('service_expected_database'))
        validate_config_selection(values)
    except RelationalClientError as error:
        raise EndpointRegistrationError(str(error)) from None


def _validate_firebird_trap_selection(profile, values, *, inheritance=False):
    """Keep invalid initial trap selections out of saved Firebird profiles."""
    identity = profile.get('profile_id') or profile.get(
        'form_contract', {}).get('profile_id')
    if identity not in {'firebird-native', 'firebird-embedded'}:
        return
    if inheritance and values.get('decfloat_traps_policy') == 'SERVER_DEFAULT':
        return
    from pgadmin.cdeadmin.providers.firebird.decfloat_traps import (
        requested_traps,
    )
    from pgadmin.cdeadmin.sdk.relational import RelationalClientError
    try:
        requested_traps(values)
    except RelationalClientError as error:
        raise EndpointRegistrationError(str(error)) from None


VERIFY_PERMISSIONS = frozenset({'network', 'secret_read'})
WORKSPACE_PERMISSIONS = frozenset({
    'network', 'secret_read', 'data_read', 'data_write', 'administer',
    'execute', 'filesystem', 'topology_admin', 'security_admin',
    'backup_admin', 'restore_admin', 'replication_admin',
    'maintenance_admin', 'upgrade_admin',
})
EMBEDDED_VERIFY_PERMISSIONS = frozenset({
    'embedded_runtime', 'filesystem',
})
EMBEDDED_WORKSPACE_PERMISSIONS = frozenset({
    'embedded_runtime', 'filesystem', 'secret_read', 'data_read', 'data_write',
    'administer', 'execute', 'topology_admin', 'security_admin',
    'backup_admin', 'restore_admin', 'replication_admin',
    'maintenance_admin', 'upgrade_admin',
})

def verification_permissions(profile, embedded):
    """What a verification needs: the network (or the embedded runtime and
    its files), and secret access only when the profile declares a secret
    (a provider whose manifest grants no secret access, such as TiKV, must
    not be asked to; owner direction 2026-11-12, one registration path)."""
    if embedded:
        return EMBEDDED_VERIFY_PERMISSIONS
    if profile.get('secret_fields') or profile.get('requires_secret'):
        return VERIFY_PERMISSIONS
    return frozenset({'network'})



def _derived_target_namespace(base_namespace, target_id):
    return str(uuid.uuid5(
        uuid.UUID(base_namespace),
        f'cdeadmin-database-target:{target_id}',
    ))


def _connection_change(method):
    """Admit local configuration changes before altering profile state."""
    @wraps(method)
    def guarded(self, server, *args, **kwargs):
        endpoint = getattr(server, 'endpoint_profile', None)
        admission = getattr(type(self.provider_registry),
                            'endpoint_configuration_change', None)
        if endpoint is None or not callable(admission):
            return method(self, server, *args, **kwargs)
        from ..providers.mysql_family.mysql_recovery_bridge import bridges
        from ..sdk import RelationalClientError
        try:
            with ExitStack() as held:
                ownership = bridges.registration_change_guard(endpoint.id)
                if isinstance(self.provider_registry, ProviderRegistry):
                    held.enter_context(admission(self.provider_registry, endpoint.id,
                                                 ownership=ownership))
                else:
                    held.enter_context(admission(self.provider_registry, endpoint.id))
                    held.enter_context(ownership)
                return method(self, server, *args, **kwargs)
        except (ProviderReleaseError, RelationalClientError) as exc:
            raise EndpointRegistrationError(str(exc)) from None
    return guarded


def _database_target_change(*, target_arg_index=None, connect_only=False):
    """Admit single-database-target changes without releasing sibling targets.

    Server-wide transport or credential mutations still use ``_connection_change``
    and rotate ``profile_generation``. Database-target attachment, activation,
    disconnect, update, and removal guard only the affected target scope (or
    unscoped bindings when no database targets are registered) and preserve
    sibling database sessions.
    """
    def decorator(method):
        @wraps(method)
        def guarded(self, server, *args, **kwargs):
            endpoint = getattr(server, 'endpoint_profile', None)
            admission = getattr(type(self.provider_registry),
                                'endpoint_configuration_change', None)
            if endpoint is None or not callable(admission):
                return method(self, server, *args, **kwargs)
            excluded = set()
            base_session_ns = getattr(endpoint, 'session_namespace', None)
            targets = list(getattr(endpoint, 'database_targets', None) or ())
            if base_session_ns and targets:
                try:
                    uuid.UUID(base_session_ns)
                    valid_ns = True
                except (TypeError, ValueError):
                    valid_ns = False
                if valid_ns:
                    affected_target_id = None
                    if (
                        target_arg_index is not None and
                        len(args) > target_arg_index
                    ):
                        affected_target_id = args[target_arg_index]
                    if connect_only and affected_target_id is not None:
                        raw_data = (
                            args[target_arg_index + 1]
                            if len(args) > target_arg_index + 1
                            else kwargs.get('data')
                        )
                        extra = {
                            k: v for k, v in dict(raw_data or {}).items()
                            if k != 'target_id'
                        }
                        if not extra:
                            affected_target_id = None
                    for item in targets:
                        item_id = getattr(item, 'id', None)
                        if not item_id:
                            continue
                        if (
                            affected_target_id is not None and
                            item_id == affected_target_id
                        ):
                            continue
                        excluded.add(
                            _derived_target_namespace(base_session_ns, item_id)
                        )
                    excluded.add(base_session_ns)
                    excluded.add(
                        _derived_target_namespace(
                            base_session_ns, 'server-scope'
                        )
                    )
            from ..providers.mysql_family.mysql_recovery_bridge import bridges
            from ..sdk import RelationalClientError
            try:
                with ExitStack() as held:
                    ownership = bridges.registration_change_guard(endpoint.id)
                    if isinstance(self.provider_registry, ProviderRegistry):
                        held.enter_context(admission(
                            self.provider_registry,
                            endpoint.id,
                            ownership=ownership,
                            exclude_session_namespaces=excluded,
                        ))
                    else:
                        held.enter_context(admission(
                            self.provider_registry, endpoint.id
                        ))
                        held.enter_context(ownership)
                    return method(self, server, *args, **kwargs)
            except (ProviderReleaseError, RelationalClientError) as exc:
                raise EndpointRegistrationError(str(exc)) from None
        return guarded
    return decorator


def _credential_change(method):
    """Ordinary discovery remains read-only; credential replacement is not."""
    guarded = _connection_change(method)

    @wraps(method)
    def verify(self, server, password=None, connect_as=None,
               database_target_id=None):
        endpoint = getattr(server, 'endpoint_profile', None)
        with self._principal_lock:
            previous_override = (
                self._principal_overrides.get((endpoint.id, database_target_id)) or
                self._principal_overrides.get(endpoint.id)
                if endpoint is not None else None)
        callback = (guarded if password or connect_as or previous_override
                    else method)
        return callback(self, server, password, connect_as, database_target_id)
    return verify


class ProtectedColumnResolver:
    """Resolve a protected pgAdmin column for its owning endpoint user."""

    def __init__(self):
        self._transient = {}
        self._session = {}
        self._lock = threading.RLock()

    def remember(self, locator, value):
        """Retain an authenticated endpoint credential for this process."""
        if isinstance(value, str):
            value = value.encode('utf-8')
        if not isinstance(value, (bytes, bytearray)) or not value:
            raise EndpointRegistrationError(
                'endpoint session password is unavailable'
            )
        buffer = bytearray(value)
        with self._lock:
            previous = self._session.pop(locator, None)
            if previous is not None:
                for index in range(len(previous)):
                    previous[index] = 0
            self._session[locator] = buffer

    def forget(self, locator):
        """Erase a retained endpoint credential."""
        with self._lock:
            buffer = self._session.pop(locator, None)
        if buffer is not None:
            for index in range(len(buffer)):
                buffer[index] = 0

    def has_usable_secret(self, locator, *, server=None, credential_target=None):
        """Return whether ``locator`` can resolve from RAM or persisted cipher."""
        try:
            source_kind, source_id, column, _credential_kind = (
                self._parse_locator(locator)
            )
        except EndpointRegistrationError:
            return False
        with self._lock:
            if locator in self._transient or locator in self._session:
                return True
        source = None
        if (
            source_kind == 'database_target' and
            credential_target is not None and
            str(getattr(credential_target, 'id', '')) == str(source_id)
        ):
            source = credential_target
        elif (
            source_kind in {'server', 'shared_server'} and
            server is not None and
            getattr(server, 'id', None) == source_id
        ):
            source = server
        else:
            try:
                if source_kind == 'database_target':
                    from pgadmin.model import EndpointDatabaseTarget
                    source_type = EndpointDatabaseTarget
                else:
                    from pgadmin.model import Server, SharedServer
                    source_type = (
                        Server if source_kind == 'server' else SharedServer
                    )
                source = source_type.query.filter_by(id=source_id).first()
            except Exception:
                source = None
        if source is None:
            return False
        if source_kind == 'database_target' and not getattr(
            source, 'registration_credentials', False
        ):
            return False
        ciphertext = getattr(source, column, None)
        if not ciphertext:
            return False
        try:
            from pgadmin.utils.master_password import get_crypt_key
            key_present, _key = get_crypt_key()
            return bool(key_present)
        except RuntimeError:
            return True
        except Exception:
            return False

    @contextmanager
    def transient(self, locator, value):
        if isinstance(value, str):
            value = value.encode('utf-8')
        if not isinstance(value, (bytes, bytearray)) or not value:
            raise EndpointRegistrationError(
                'endpoint verification password is unavailable'
            )
        buffer = bytearray(value)
        with self._lock:
            if locator in self._transient:
                raise EndpointRegistrationError(
                    'endpoint credential is already in use'
                )
            self._transient[locator] = buffer
        try:
            yield
        finally:
            with self._lock:
                self._transient.pop(locator, None)
            for index in range(len(buffer)):
                buffer[index] = 0

    def __call__(self, locator, context, _purpose, principal):
        source_kind, source_id, column, credential_kind = (
            self._parse_locator(locator)
        )
        from flask_login import current_user
        from pgadmin.model import Server, SharedServer
        from pgadmin.utils.crypto import decrypt
        from pgadmin.utils.master_password import get_crypt_key

        if source_kind == 'database_target':
            from pgadmin.model import EndpointDatabaseTarget
            source_type = EndpointDatabaseTarget
        else:
            source_type = Server if source_kind == 'server' else SharedServer
        source = source_type.query.filter_by(id=source_id).first()
        endpoint = (getattr(source, 'endpoint', None)
                    if source_kind == 'database_target'
                    else getattr(source, 'endpoint_profile', None))
        owner = (getattr(endpoint, 'legacy_server', None) or
                 getattr(endpoint, 'legacy_shared_server', None)) if (
                     source_kind == 'database_target') else source
        if source_kind == 'database_target' and not getattr(
                source, 'registration_credentials', False):
            raise EndpointRegistrationError('registration credential is unavailable')
        expected_principal = (
            f'user:{owner.user_id}' if owner is not None else None
        )
        if source is None or endpoint is None or owner is None or (
            endpoint.id != context.endpoint_id or
            principal != expected_principal or
            not current_user.is_authenticated or
            current_user.id != owner.user_id
        ):
            raise EndpointRegistrationError(
                'protected endpoint credential is unavailable'
            )
        with self._lock:
            transient = self._transient.get(locator)
            if transient is not None:
                value = bytes(transient)
                return self._select_credential(
                    value, column, credential_kind
                )
            retained = self._session.get(locator)
            if retained is not None:
                value = bytes(retained)
                return self._select_credential(
                    value, column, credential_kind
                )
        ciphertext = getattr(source, column, None)
        try:
            key_present, key = get_crypt_key()
            if ciphertext is not None and key_present:
                return self._select_credential(
                    decrypt(ciphertext, key), column, credential_kind
                )
        except Exception:
            raise EndpointRegistrationError(
                'protected endpoint credential is unavailable'
            ) from None
        raise EndpointRegistrationError(
            'protected endpoint credential is unavailable'
        )

    @staticmethod
    def _select_credential(value, column, credential_kind):
        if credential_kind is None:
            return value
        legacy_kind = (
            'database_password' if column in {'password', 'registration_password'}
            else 'tunnel_password'
        )
        return credential_from_protected_value(
            value, credential_kind, legacy_kind=legacy_kind
        )

    @staticmethod
    def _parse_locator(locator):
        try:
            parts = locator.split(':')
            if len(parts) not in {3, 4}:
                raise ValueError
            source_kind, raw_id, column = parts[:3]
            credential_kind = (parts[3] if len(parts) == 4 else
                               'database_password' if source_kind == 'database_target' else None)
            source_id = (str(uuid.UUID(raw_id)) if source_kind == 'database_target'
                         else int(raw_id))
        except (AttributeError, TypeError, ValueError) as exc:
            raise EndpointRegistrationError(
                'protected endpoint credential locator is invalid'
            ) from exc
        if (source_kind == 'database_target' and column != 'registration_password') or (
            source_kind != 'database_target' and (
                source_kind not in {'server', 'sharedserver'} or
                column not in {'password', 'tunnel_password'})):
            raise EndpointRegistrationError(
                'protected endpoint credential locator is invalid'
            )
        if credential_kind is not None and not credential_kind.strip():
            raise EndpointRegistrationError(
                'protected endpoint credential locator is invalid'
            )
        return source_kind, source_id, column, credential_kind


class EndpointService:
    """Manage provider endpoint verification without legacy driver routing."""

    def __init__(self, provider_registry, security_service, route_health=None):
        self.provider_registry = provider_registry
        self.security_service = security_service
        self.route_health = route_health or RouteHealthRegistry()
        self.resolver = ProtectedColumnResolver()
        self._principal_overrides = {}
        self._principal_lock = threading.RLock()
        self.security_service.secrets.register_resolver(
            RESOLVER_ID, self.resolver
        )

    @_connection_change
    def create_initial_embedded_database(self, server):
        """Explicit Firebird file creation before endpoint verification."""
        endpoint, profile = self._managed_endpoint(server)
        if profile['profile_id'] != 'firebird-embedded':
            raise EndpointRegistrationError(
                'This interface does not admit explicit embedded bootstrap')
        if len(endpoint.routes) != 1:
            raise EndpointRegistrationError(
                'Embedded database creation requires one local route')
        route = self._route_configuration(endpoint.routes[0])
        context = self._context(
            endpoint, EMBEDDED_VERIFY_PERMISSIONS | {'administer'})
        try:
            observation = self.provider_registry.resolve(
                context).instance.create_initial_database({'route': route})
            self.retain_created_database(
                server, observation['endpoint_database_target'])
        except Exception as exc:
            raise EndpointRegistrationError(str(exc)) from None
        return observation

    @_credential_change
    def verify_server(self, server, password=None, connect_as=None,
                      database_target_id=None):
        try:
            return self._verify_server(
                server, password, connect_as, database_target_id)
        except EndpointRegistrationError:
            raise
        except Exception:
            # Includes failures recording verification after native auth.
            # Never allow driver/crypto/SQL bind text into a server traceback.
            from pgadmin.model import db
            try:
                db.session.rollback()
            except Exception:
                pass
            try:
                self.forget_server_credentials(server)
            except Exception:
                pass
            raise EndpointRegistrationError(
                'endpoint verification could not be completed') from None

    def _verify_server(self, server, password=None, connect_as=None,
                       database_target_id=None):
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is None or endpoint.provider_version is None:
            raise EndpointRegistrationError(
                'server is not a provider-managed endpoint'
            )
        profile = registration_profile(endpoint.profile_id)
        # Explicit database verification uses the selected target below.
        database_override = (
            self._server_scope_database(endpoint)
            if database_target_id is None else Ellipsis)
        database_options = None
        credential_target = None
        if database_target_id is not None:
            target = self._owned_database_target(endpoint, database_target_id)
            database_override = target.database
            credential_target = target
            database_options = self._database_target_configuration(target)
        principal_key = ((endpoint.id, credential_target.id) if
                         secret_model(credential_target) else endpoint.id)
        connect_as = self._validated_principal_override(connect_as)
        if endpoint.profile_id == 'firebird-native' and not password:
            # A saved/default password must never be tried under a different
            # database identity. Native password-plugin tests run on Linux;
            # Windows/macOS teams must repeat saved/prompted/alternate flows
            # with their clients. Win_Sspi is a separate platform contract.
            with self._principal_lock:
                previous_user = self._principal_overrides.get(principal_key)
            if connect_as or previous_user:
                raise EndpointRegistrationError(
                    'Enter the password explicitly when changing the '
                    'Firebird connection user, or disconnect before '
                    'reconnecting with saved default credentials')
        embedded = profile['route_kind'] == 'embedded_file'
        context = self._verification_context(endpoint, profile, embedded)
        discovered = None
        selected_route = None
        failures = []
        secret_values = (
            tuple(password.values())
            if isinstance(password, dict) else (password,)
        )
        try:
            candidates = self.route_health.candidates(
                endpoint.id, endpoint.routes
            )
        except RouteSelectionError as exc:
            raise EndpointRegistrationError(str(exc)) from exc
        for route_model in candidates:
            route, reference = self._route_and_reference(
                server, endpoint, profile, route_model=route_model,
                principal_override=connect_as,
                database_override=database_override,
                database_options=database_options,
                credential_target=credential_target,
            )
            transient = self._transient_credentials(
                endpoint, route, reference, password
            )
            try:
                with transient:
                    discovered = self.provider_registry.resolve(
                        context
                    ).instance.discover_endpoint({'route': route})
            except Exception as exc:
                detail = redact_text(
                    str(exc), secret_values=secret_values
                ).strip()
                if detail and detail not in failures:
                    failures.append(detail)
                self.route_health.record_failure(endpoint.id, route_model.id)
                continue
            self.route_health.record_success(endpoint.id, route_model.id)
            selected_route = route_model
            break
        if discovered is None:
            self._record_verification(endpoint, 'failed')
            raise EndpointRegistrationError(
                'endpoint verification failed' + (
                    f': {"; ".join(failures)}' if failures else ''
                )
            )
        if password:
            self._remember_credentials(endpoint, route, reference, password)
        verified = discovered['verified_runtime']
        self._record_verification(
            endpoint,
            'verified',
            verified.get('engine_id'),
            verified.get('version'),
            verified.get('evidence_reference'),
        )
        with self._principal_lock:
            default_user = (credential_target.registration_user if
                            secret_model(credential_target) else
                            self._route_configuration(selected_route).get('user'))
            if connect_as and connect_as != default_user:
                self._principal_overrides[principal_key] = connect_as
            else:
                self._principal_overrides.pop(principal_key, None)
        return {
            'endpoint_id': endpoint.id,
            'profile_id': endpoint.profile_id,
            'profile_version': endpoint.profile_version,
            'verification_state': 'verified',
            'verified_runtime_family': verified.get('engine_id'),
            'verified_runtime_version': verified.get('version'),
            'version_support': verified.get('version_support'),
            'evidence_reference': verified.get('evidence_reference'),
            'selected_route_id': selected_route.id,
            'connected_as': connect_as or route.get('user'),
            'uses_default_user': not connect_as or (
                connect_as == default_user
            ),
        }

    @staticmethod
    def _server_scope_database(endpoint):
        """Return the database override for verifying the endpoint itself.

        Firebird endpoint verification is a Services API attachment. A
        retained active database may be offline or missing during recovery;
        it must not turn server authentication into a database attachment.
        Other profiles verify through their active database, if any.
        """
        return None if endpoint.profile_id == 'firebird-native' else Ellipsis

    def _probe_new_credentials(self, server, endpoint, profile, route_model,
                               credential_values):
        """Test credentials typed into an endpoint edit before keeping them.

        Connect keeps a typed password only after it works; an edit follows
        the same rule (2026-11-05). Only the edited primary route is tried,
        as the endpoint's own default user: no alternate connection user,
        and no database that signs in with credentials of its own. Route
        health is not recorded, and nothing is retained on failure.

        As with Connect, the test relies on admission having released
        providers that hold native sessions, and on provider clients opening
        a temporary connection from the route given when no session handle
        is passed, so an existing authenticated connection cannot answer.
        """
        database_override = self._server_scope_database(endpoint)
        active = next((item for item in getattr(
            endpoint, 'database_targets', ()) if item.active), None)
        if database_override is Ellipsis and secret_model(active):
            # The active database signs in as its own user, so test the
            # endpoint's default credentials at server scope instead.
            database_override = None
        embedded = profile['route_kind'] == 'embedded_file'
        try:
            route, reference = self._route_and_reference(
                server, endpoint, profile, route_model=route_model,
                principal_override=None, database_override=database_override,
            )
            context = self._verification_context(endpoint, profile, embedded)
            with self._transient_credentials(
                    endpoint, route, reference, credential_values):
                self.provider_registry.resolve(
                    context
                ).instance.discover_endpoint({'route': route})
        except Exception as exc:
            detail = redact_text(
                str(exc), secret_values=tuple(credential_values.values())
            ).strip()
            raise EndpointRegistrationError(
                'the new credentials were not kept because the connection '
                'test failed' + (f': {detail}' if detail else '')
            ) from None

    @staticmethod
    def _validated_principal_override(value):
        if value in (None, ''):
            return None
        if not isinstance(value, str):
            raise EndpointRegistrationError(
                'alternate connection user must be text'
            )
        value = value.strip()
        if not value or len(value) > 255 or any(
            character in value for character in ('\x00', '\r', '\n')
        ):
            raise EndpointRegistrationError(
                'alternate connection user is invalid'
            )
        return value

    def _remember_credentials(self, endpoint, route, primary, values):
        if primary is None or not values:
            return
        payload = (
            encode_credential_bundle(values)
            if isinstance(values, dict) else values
        )
        reference_ids = set(
            route.get('credential_references', {}).values()
        )
        reference_ids.add(primary.reference_id)
        models = {
            item.id: item for item in [*endpoint.secret_references,
                                      *secret_models(endpoint)]
        }
        for reference_id in sorted(reference_ids):
            model = models.get(reference_id)
            if model is not None:
                self.resolver.remember(model.secret_reference, payload)

    @_connection_change
    def forget_server_credentials(self, server):
        """Erase process-retained credentials for one endpoint."""
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is None:
            return
        with self._principal_lock:
            for key in list(self._principal_overrides):
                if key == endpoint.id or (isinstance(key, tuple) and key[0] == endpoint.id):
                    self._principal_overrides.pop(key, None)
        for model in [*getattr(endpoint, 'secret_references', ()),
                      *secret_models(endpoint)]:
            self.resolver.forget(model.secret_reference)

    @_connection_change
    def clear_saved_credentials(self, server):
        """Clear this endpoint and its aliases after pending-work admission."""
        from pgadmin.model import db
        from .registration_credentials import clear
        self.forget_server_credentials(server)
        with protected_configuration_write(db.session):
            server.password = None
            server.save_password = 0
            clear(server)
            db.session.commit()

    @_connection_change
    def release_native_connections(self, server, release):
        """Protect shared SQL ownership while releasing preserved native handles."""
        return release()

    @_connection_change
    def disconnect_server(self, server):
        """Disconnect provider state without entering PostgreSQL drivers.

        Active work must be explicitly completed/closed first; admission
        refuses to erase credentials beneath a live transaction. Saved default
        credentials remain encrypted, while prompted/alternate ones are erased.
        Windows/macOS teams must repeat credential erasure and native release
        tests with their platform's client library and password storage.
        """
        self.forget_server_credentials(server)
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is not None:
            from ..providers.mysql_family.mysql_recovery_bridge import bridges
            bridges.detach_endpoint(endpoint.id)
            self._record_verification(endpoint, 'unverified')

    @contextmanager
    def _transient_credentials(self, endpoint, route, primary, values):
        if primary is None or not values:
            yield
            return
        payload = (
            encode_credential_bundle(values)
            if isinstance(values, dict) else values
        )
        reference_ids = set(
            route.get('credential_references', {}).values()
        )
        reference_ids.add(primary.reference_id)
        models = {
            item.id: item for item in [*endpoint.secret_references,
                                      *secret_models(endpoint)]
        }
        with ExitStack() as stack:
            for reference_id in sorted(reference_ids):
                model = models.get(reference_id)
                if model is not None:
                    stack.enter_context(self.resolver.transient(
                        model.secret_reference, payload
                    ))
            yield

    def has_usable_credentials(self, server, database_target=None):
        """Return whether ``server`` has usable credentials right now.

        Process-only RAM passwords do not survive a process restart; when no
        encrypted password is saved in SQLite and no RAM secret is retained in
        ``self.resolver``, the endpoint requires credential re-verification.
        """
        if self._is_preserved_postgresql(server):
            return True
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is None or getattr(endpoint, 'provider_version', None) is None:
            return False
        try:
            profile = registration_profile(endpoint.profile_id)
        except Exception:
            return False
        if profile.get('route_kind') == 'embedded_file':
            return True
        routes = list(getattr(endpoint, 'routes', None) or ())
        if not routes:
            return False
        route_model = min(routes, key=lambda item: (item.priority, item.id))
        credential_target = database_target
        database_override = Ellipsis
        database_options = None
        if credential_target is not None:
            database_override = getattr(credential_target, 'database', Ellipsis)
            try:
                database_options = self._database_target_configuration(
                    credential_target
                )
            except Exception:
                database_options = None
        try:
            _route, reference = self._route_and_reference(
                server, endpoint, profile, route_model=route_model,
                database_override=database_override,
                database_options=database_options,
                credential_target=credential_target,
            )
        except EndpointRegistrationError:
            return False
        if reference is None:
            return True
        effective_target = credential_target
        if effective_target is None:
            effective_target = next((
                item for item in getattr(endpoint, 'database_targets', ())
                if getattr(item, 'active', False)
            ), None)
        return self.resolver.has_usable_secret(
            reference.locator,
            server=server,
            credential_target=effective_target,
        )

    def effective_verification_state(self, server, database_target=None):
        """Derive runtime verification state from both identity and usable auth."""
        if self._is_preserved_postgresql(server):
            return 'verified'
        endpoint = getattr(server, 'endpoint_profile', None)
        runtime = getattr(endpoint, 'runtime_identity', None)
        if runtime is None:
            return 'unverified'
        state = getattr(runtime, 'verification_state', None) or 'unverified'
        if state != 'verified':
            return state
        if not self.has_usable_credentials(server, database_target=database_target):
            return 'unverified'
        return 'verified'

    def workspace(self, server, database_target_id=Ellipsis):
        """Build a verified endpoint DTO without exposing credentials.

        A retained ``database_target_id`` lets the Object Explorer browse one
        database without changing the endpoint's active query target.  An
        explicit ``None`` requests server scope.  Each database target (and
        server scope) gets derived pool, session, and cache namespaces so
        sibling database sessions and caches stay strictly isolated.
        """
        endpoint = getattr(server, 'endpoint_profile', None)
        # The browser's name for "no database, the server itself" (the Security Manager at
        # server scope sends it on every request); callers that read one directly need not.
        if database_target_id == 'cdeadmin-server-scope':
            database_target_id = None
        if self._is_preserved_postgresql(server):
            return self._postgresql_workspace(server, endpoint, database_target_id)
        if endpoint is None or endpoint.provider_version is None:
            raise EndpointRegistrationError(
                'server is not a provider-managed endpoint'
            )
        runtime = endpoint.runtime_identity
        if runtime is None or runtime.verification_state != 'verified':
            raise EndpointRegistrationError(
                'endpoint must be verified before opening a workspace'
            )
        profile = registration_profile(endpoint.profile_id)
        embedded = profile['route_kind'] == 'embedded_file'
        desired_permissions = (
            EMBEDDED_WORKSPACE_PERMISSIONS
            if embedded else WORKSPACE_PERMISSIONS
        )
        identity_context = self._context(endpoint, ())
        admitted_permissions = (
            self.provider_registry.admitted_permissions(identity_context)
        )
        context = self._context(
            endpoint, desired_permissions.intersection(admitted_permissions)
        )
        candidates = self.route_health.candidates(
            endpoint.id, endpoint.routes
        )
        database_override = Ellipsis
        database_options = None
        credential_target = None
        target_cache_id = None
        if database_target_id is not Ellipsis:
            if database_target_id is None:
                database_override = None
                target_cache_id = 'server-scope'
            else:
                target = self._owned_database_target(
                    endpoint, database_target_id
                )
                database_override = target.database
                credential_target = target
                database_options = self._database_target_configuration(
                    target
                )
                target_cache_id = target.id
        else:
            active_target = next((
                item for item in getattr(endpoint, 'database_targets', ())
                if getattr(item, 'active', False)
            ), None)
            if active_target is not None:
                target_cache_id = active_target.id
        route, _reference = self._route_and_reference(
            server, endpoint, profile, route_model=candidates[0],
            database_override=database_override,
            database_options=database_options,
            credential_target=credential_target,
        )
        if (
            _reference is not None and
            isinstance(self.provider_registry, ProviderRegistry) and
            getattr(endpoint, 'secret_references', None)
        ):
            effective_target = credential_target or next((
                item for item in getattr(endpoint, 'database_targets', ())
                if getattr(item, 'active', False)
            ), None)
            if not self.resolver.has_usable_secret(
                _reference.locator,
                server=server,
                credential_target=effective_target,
            ):
                raise SecretAccessError(
                    'Endpoint credentials are required; verify this server connection'
                )
        route_candidates = [
            self._route_and_reference(
                server, endpoint, profile, route_model=item,
                database_override=database_override,
                database_options=database_options,
                credential_target=credential_target,
            )[0]
            for item in candidates
        ]
        if target_cache_id is not None:
            context = replace(
                context,
                cache_namespace=_derived_target_namespace(
                    context.cache_namespace, target_cache_id
                ),
                session_namespace=_derived_target_namespace(
                    context.session_namespace, target_cache_id
                ),
                pool_namespace=_derived_target_namespace(
                    context.pool_namespace, target_cache_id
                ),
            )
        binding = self.provider_registry.resolve(context)
        identity = dict(binding.manifest['identity'])
        endpoint_payload = {
            'identity': identity,
            'endpoint_id': endpoint.id,
            'mode': endpoint.endpoint_mode,
            'declared_runtime': {
                'engine_id': runtime.declared_runtime_family,
                'version': runtime.declared_runtime_version,
            },
            'verified_runtime': {
                'engine_id': runtime.verified_runtime_family,
                'version': runtime.verified_runtime_version,
                'verification_state': runtime.verification_state,
                'evidence_reference': (
                    runtime.verification_evidence_reference
                ),
            },
            'route': route,
            'route_candidates': route_candidates,
            'route_health': self.route_health.snapshot(endpoint.id),
            'capability_generation': context.cache_namespace,
            'extensions': {},
        }
        root_resource = {
            'identity': identity,
            'endpoint_id': endpoint.id,
            'resource_id': (
                f'endpoint:{endpoint.id}:scope:{target_cache_id}'
                if target_cache_id is not None else f'endpoint:{endpoint.id}'
            ),
            'identity_kind': 'cdeadmin-endpoint-id',
            'resource_kind': 'server',
            'model_family': endpoint.experience_family,
            'display_name': server.name,
            'parent_resource_id': None,
            'display_path': [server.name],
            'authority_path': [
                runtime.declared_runtime_family, 'endpoint', endpoint.id,
            ],
            'is_virtual': True,
            'generation': context.cache_namespace,
            'capability_ids': [],
            'extensions': {'cdeadmin': {'workspace_root': True}},
        }
        return context, endpoint_payload, root_resource

    def route_catalog(self, server):
        """Return owner-safe, credential-free persistent route definitions."""
        if self._is_preserved_postgresql(server):
            endpoint = server.endpoint_profile
            return {
                'endpoint_id': endpoint.id, 'profile_id': endpoint.profile_id,
                'supports_multiple_routes': False, 'default_port': 5432,
                'connection_fields': [], 'database_targeting': {},
                'server_forms': {'forms': {}}, 'database_forms': {'forms': {}},
                'routes': [{'route_id': f'postgresql-server:{server.id}',
                            'route_kind': 'network', 'priority': 0,
                            'configuration': {'host': server.host, 'port': server.port,
                                              'user': server.username}, 'health': {}}],
            }

        endpoint, profile = self._managed_endpoint(server)
        routes = []
        for model in sorted(
            endpoint.routes, key=lambda item: (item.priority, item.id)
        ):
            configuration = self._route_configuration(model)
            configuration.pop('credential_references', None)
            configuration.pop('credential_reference_id', None)
            configuration.pop('principal_reference', None)
            routes.append({
                'route_id': model.id,
                'route_kind': model.route_kind,
                'priority': model.priority,
                'configuration': configuration,
                'health': self.route_health.snapshot(endpoint.id).get(
                    model.id, {}
                ),
            })
        return {
            'endpoint_id': endpoint.id,
            'profile_id': profile['profile_id'],
            'supports_multiple_routes': profile['route_kind'] == 'network',
            'default_port': profile.get('default_port'),
            'connection_fields': profile.get('connection_fields', []),
            'database_targeting': profile.get('database_targeting', {}),
            'server_forms': profile['form_contract']['server'],
            'database_forms': profile['form_contract']['database'],
            'routes': routes,
        }

    def database_catalog(self, server):
        """Return database targets without confusing them with routes."""
        if self._is_preserved_postgresql(server):
            from pgadmin.utils.driver.registry import DriverRegistry
            manager = DriverRegistry.get('psycopg3').connection_manager(server.id)
            connection = manager.connection()
            if not connection.connected():
                raise EndpointRegistrationError('PostgreSQL must be connected before reading databases')
            status, result = connection.execute_dict(
                'SELECT oid AS did, datname, datallowconn FROM pg_catalog.pg_database ORDER BY datname')
            if not status:
                raise EndpointRegistrationError('PostgreSQL database catalog could not be read')
            targets = [{'target_id': f"postgresql-database:{row['did']}",
                        'database': row['datname'], 'display_name': row['datname'],
                        'active': row['datname'] == connection.db,
                        'allow_connection': row['datallowconn'], 'configuration': {}}
                       for row in result['rows']]
            return {'endpoint_id': server.endpoint_profile.id, 'mode': 'required',
                    'multiple': True, 'target_management': False,
                    'server_verification': False, 'create_and_activate': False,
                    'active_target_id': next((t['target_id'] for t in targets if t['active']), None),
                    'legacy_route_database': None, 'targets': targets,
                    'forms': {'forms': {}}}

        endpoint, profile = self._managed_endpoint(server)
        targeting = profile.get('database_targeting', {})
        targets = [self._database_target_value(item) for item in sorted(
            endpoint.database_targets,
            key=lambda item: (not item.active, item.display_name, item.id),
        )]
        legacy_database = None
        if not targets:
            route = min(
                endpoint.routes,
                key=lambda item: (item.priority, item.id),
                default=None,
            )
            if route is not None:
                legacy_database = self._route_configuration(route).get(
                    'database'
                )
        return {
            'endpoint_id': endpoint.id,
            'mode': targeting.get('mode', 'required'),
            'multiple': targeting.get('multiple') is True,
            'target_management': True,
            'server_verification': (
                targeting.get('server_verification') is True
            ),
            'create_and_activate': (
                targeting.get('create_and_activate') is True
            ),
            'active_target_id': next((
                item['target_id'] for item in targets if item['active']
            ), None),
            'legacy_route_database': legacy_database,
            'targets': targets,
            'forms': profile['form_contract']['database'],
        }

    @_database_target_change()
    def attach_database(self, server, data):
        """Verify, retain and activate one database on an existing server."""
        from pgadmin.model import EndpointDatabaseTarget, db

        endpoint, profile = self._managed_endpoint(server)
        self._require_database_target_management(profile)
        database, display_name = self._database_target_input(data)
        configuration = self._database_form_values(
            profile, 'define', data
        )
        existing = self._unambiguous_database_target(endpoint, database)
        self._verify_database_target(
            server, endpoint, profile, database,
            database_options=configuration, credential_target=existing,
        )
        for item in endpoint.database_targets:
            item.active = False
        if existing is None:
            existing = EndpointDatabaseTarget(
                id=str(uuid.uuid4()), endpoint_id=endpoint.id,
                display_name=display_name, database=database,
                configuration=self._encoded_route(configuration), active=True,
            )
            db.session.add(existing)
        else:
            existing.display_name = display_name
            existing.configuration = self._encoded_route(configuration)
            existing.active = True
        self._remove_route_databases(endpoint)
        db.session.commit()
        return self.database_catalog(server)

    @_database_target_change(target_arg_index=0)
    def update_database_target(self, server, target_id, data):
        """Edit one provider-owned database connection definition."""
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        self._require_database_target_management(profile)
        target = self._owned_database_target(endpoint, target_id)
        request = dict(data or {})
        request.setdefault('display_name', target.display_name)
        display_name = request['display_name']
        forbidden_display_characters = ('\x00', '\r', '\n')
        if not isinstance(display_name, str) or not display_name.strip() or (
            len(display_name.strip()) > 256 or
            any(character in display_name
                for character in forbidden_display_characters)
        ):
            raise EndpointRegistrationError(
                'database target display name is invalid'
            )
        configuration = self._database_form_values(
            profile, 'edit', request
        )
        self._verify_database_target(
            server, endpoint, profile, target.database,
            database_options=configuration, credential_target=target,
        )
        target.display_name = display_name.strip()
        target.configuration = self._encoded_route(configuration)
        db.session.commit()
        return self.database_catalog(server)

    @_database_target_change(target_arg_index=0, connect_only=True)
    def activate_database(self, server, target_id, data=None):
        """Verify and select an already retained database target."""
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        self._require_database_target_management(profile)
        target = self._owned_database_target(endpoint, target_id)
        request = dict(data or {})
        request.pop('target_id', None)
        connect_values = self._database_form_values(
            profile, 'connect', request
        )
        configuration = self._database_target_configuration(target)
        configuration.update(connect_values)
        self._verify_database_target(
            server, endpoint, profile, target.database,
            database_options=configuration, credential_target=target,
        )
        for item in endpoint.database_targets:
            item.active = item.id == target.id
        target.configuration = self._encoded_route(configuration)
        db.session.commit()
        return self.database_catalog(server)

    @_database_target_change()
    def disconnect_database(self, server):
        """Return an endpoint to server scope after verifying that scope."""
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        targeting = self._require_database_target_management(profile)
        if not targeting.get('server_verification'):
            raise EndpointRegistrationError(
                'the endpoint cannot operate without a database'
            )
        self._verify_database_target(
            server, endpoint, profile, None
        )
        for item in endpoint.database_targets:
            item.active = False
        self._remove_route_databases(endpoint)
        db.session.commit()
        return self.database_catalog(server)

    @_database_target_change(target_arg_index=0)
    def delete_database_target(self, server, target_id, data=None):
        """Forget an attachment; this never drops the provider database."""
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        self._require_database_target_management(profile)
        target = self._owned_database_target(endpoint, target_id)
        request = dict(data or {})
        request.pop('target_id', None)
        self._database_form_values(profile, 'remove', request)
        confirmation = request.get('confirmation')
        if confirmation not in {target.database, target.display_name}:
            raise EndpointRegistrationError(
                'database removal confirmation must match its native or '
                'display name'
            )
        was_active = target.active
        remaining = [
            item for item in endpoint.database_targets if item.id != target.id
        ]
        with self._database_catalog_transaction():
            db.session.delete(target)
            if was_active:
                if remaining:
                    min(
                        remaining,
                        key=lambda item: (item.display_name, item.id),
                    ).active = True
        return self.database_catalog(server)

    @staticmethod
    @contextmanager
    def _database_catalog_transaction():
        """Persist local connection metadata; never touch native sessions."""
        from pgadmin.model import db

        try:
            yield
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def retain_created_database(self, server, target):
        """Activate a provider-created database after its driver succeeds."""
        _endpoint, profile = self._managed_endpoint(server)
        targeting = profile.get('database_targeting', {})
        if not targeting.get('create_and_activate'):
            return None
        return self._retain_database_target(
            server, target, new_identity=profile.get('engine_id') == 'firebird')

    def retain_registered_database(self, server, target):
        """Make a registration database a first-class endpoint child."""
        return self._retain_database_target(server, target)

    @_database_target_change()
    def _retain_database_target(self, server, target, *, new_identity=False):
        from pgadmin.model import EndpointDatabaseTarget, db

        endpoint, _profile = self._managed_endpoint(server)
        database, display_name = self._database_target_input(target)
        with self._database_catalog_transaction():
            if new_identity and any(item.display_name == display_name
                                    for item in endpoint.database_targets):
                raise EndpointRegistrationError(
                    'Created database registration name already exists; '
                    'inspect local registrations without repeating native creation')
            model = (None if new_identity else
                     self._unambiguous_database_target(endpoint, database))
            for item in endpoint.database_targets:
                item.active = False
            if model is None:
                model = EndpointDatabaseTarget(
                    id=str(uuid.uuid4()), endpoint_id=endpoint.id,
                    display_name=display_name, database=database,
                    configuration='{}', active=True,
                )
                db.session.add(model)
            else:
                model.display_name = display_name
                model.active = True
            self._remove_route_databases(endpoint)
        return self.database_catalog(server)

    @_connection_change
    def create_route(self, server, data):
        """Create a validated alternate route for one network endpoint."""
        from pgadmin.model import EndpointRoute, db

        endpoint, profile = self._managed_endpoint(server)
        if profile['route_kind'] != 'network':
            raise EndpointRegistrationError(
                'embedded endpoints do not support alternate routes'
            )
        configuration = self._validated_route(profile, data)
        route_id = str(uuid.uuid4())
        priorities = {item.priority for item in endpoint.routes}
        priority = data.get(
            'priority', max(priorities, default=-1) + 1
        )
        self._validate_route_priority(priority, priorities)
        model = EndpointRoute(
            id=route_id,
            endpoint_id=endpoint.id,
            route_kind='network',
            route_reference=f'cde-route:{route_id}',
            priority=priority,
            configuration=self._encoded_route(configuration),
        )
        db.session.add(model)
        self._stale(endpoint)
        db.session.commit()
        return self.route_catalog(server)

    @_connection_change
    def update_route(self, server, route_id, data):
        """Replace admitted values on a persistent route."""
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        model = self._owned_route(endpoint, route_id)
        existing = self._route_configuration(model)
        configuration = self._validated_route(profile, data, existing)
        priorities = {
            item.priority for item in endpoint.routes if item.id != model.id
        }
        priority = data.get('priority', model.priority)
        self._validate_route_priority(priority, priorities)
        model.priority = priority
        model.configuration = self._encoded_route(configuration)
        self.route_health.clear(endpoint.id, model.id)
        self._stale(endpoint)
        db.session.commit()
        return self.route_catalog(server)

    @_connection_change
    def update_endpoint_profile(self, server, data):
        """Update one endpoint through its exact provider server form."""
        from pgadmin.model import db

        try:
            with protected_configuration_write(db.session):
                return self._update_endpoint_profile(server, data)
        except EndpointRegistrationError:
            # A failed save must not leave newly supplied session-only secrets
            # active against the rolled-back route or principal.
            self.forget_server_credentials(server)
            raise

    def _update_endpoint_profile(self, server, data):
        from pgadmin.model import db

        endpoint, profile = self._managed_endpoint(server)
        values = self._server_form_values(profile, 'edit', data)
        name = values.pop('name')
        save_password = values.pop(
            'save_password', bool(getattr(server, 'save_password', False))
        )
        route = min(
            endpoint.routes,
            key=lambda item: (item.priority, item.id),
            default=None,
        )
        if route is None:
            raise EndpointRegistrationError(
                'endpoint has no provider-owned connection route'
            )
        existing = self._route_configuration(route)
        route_input = {'priority': route.priority}
        if profile['route_kind'] == 'network':
            route_input.update({
                key: values.pop(source)
                for key, source in (
                    ('host', 'host'), ('port', 'port'),
                    ('user', 'username'),
                ) if source in values
            })
        secret_fields = {
            field['field_id']: field
            for field in profile.get('secret_fields', [])
        }
        supplied_secrets = {
            key: values.pop(key) for key in tuple(values)
            if key in secret_fields and values[key] not in (None, '')
        }
        for field in profile.get('connection_fields', []):
            field_id = field['field_id']
            if field_id in values:
                route_input[f'cde_route_{field_id}'] = values[field_id]
            elif field_id in data and data[field_id] in (None, ''):
                # An explicit clear differs from an omitted partial-update
                # field. Required/visibility checks already ran above; route
                # validation owns removal of this optional configuration key.
                route_input[f'cde_route_{field_id}'] = data[field_id]
        route_configuration = self._validated_route(
            profile, route_input, existing
        )
        credential_values = {
            secret_fields[field_id]['secret_kind']: value
            for field_id, value in supplied_secrets.items()
        }
        if credential_values:
            active_kinds = {
                field['secret_kind']
                for field in active_secret_fields(profile, route_configuration)
            }
            unavailable = sorted(set(credential_values) - active_kinds)
            if unavailable:
                raise EndpointRegistrationError(
                    'endpoint credentials are unavailable for the selected '
                    'authentication method: ' + ', '.join(unavailable)
                )
            route_configuration['credential_kinds'] = sorted(
                credential_values
            )
        elif not save_password:
            route_configuration.pop('credential_kinds', None)
        route.configuration = self._encoded_route(route_configuration)
        server.name = name
        if profile.get('secret_fields'):
            protected = None
            if save_password:
                import config

                if not config.ALLOW_SAVE_PASSWORD:
                    raise EndpointRegistrationError(
                        'saving endpoint credentials is disabled'
                    )
                if credential_values:
                    # Key and policy first, as Connect does, then the test.
                    protected = encrypted_credentials(
                        encode_credential_bundle(credential_values)
                    )
                elif not getattr(server, 'password', None):
                    raise EndpointRegistrationError(
                        'default connection credentials must be entered '
                        'before they can be saved'
                    )
            if credential_values:
                self._probe_new_credentials(
                    server, endpoint, profile, route, credential_values
                )
            if save_password:
                if protected is not None:
                    server.password = protected
                server.save_password = 1
            else:
                server.password = None
                server.save_password = 0
                self.forget_server_credentials(server)
                if credential_values:
                    _route, reference = self._route_and_reference(
                        server, endpoint, profile, route_model=route
                    )
                    self._remember_credentials(
                        endpoint, _route, reference, credential_values
                    )
        with self._principal_lock:
            self._principal_overrides.pop(endpoint.id, None)
        self.route_health.clear(endpoint.id, route.id)
        # Only after any credential test has passed: a new generation retires
        # (closes) the endpoint's existing provider instances, which a
        # refused edit must leave alone.
        self._stale(endpoint)
        # The navigator still reads these compatibility fields. Keep them in
        # step with the validated primary route, not the pre-edit address.
        if profile['route_kind'] == 'network':
            server.host = route_configuration['host']
            server.port = route_configuration['port']
            server.username = route_configuration.get('user', '')
        db.session.commit()
        return {
            'display_name': server.name,
            'navigator_label': server_display_name(
                'localhost' if profile['route_kind'] == 'embedded_file'
                else getattr(server, 'host', None), server.name),
            'route_catalog': self.route_catalog(server),
        }

    @_connection_change
    def validate_endpoint_removal(self, server, data):
        """Admit endpoint removal through the provider's exact form."""
        endpoint, profile = self._managed_endpoint(server)
        values = self._server_form_values(profile, 'remove', data)
        if values.get('confirmation') != server.name:
            raise EndpointRegistrationError(
                'confirmation must exactly match the connection profile name'
            )
        from ..providers.mysql_family.mysql_recovery_bridge import bridges
        bridges.detach_endpoint(endpoint.id)
        return {
            'endpoint_id': endpoint.id,
            'display_name': server.name,
        }

    @_connection_change
    def delete_route(self, server, route_id):
        """Delete one alternate route while retaining a usable endpoint."""
        from pgadmin.model import db

        endpoint, _profile = self._managed_endpoint(server)
        if len(endpoint.routes) <= 1:
            raise EndpointRegistrationError(
                'the final endpoint route cannot be deleted'
            )
        model = self._owned_route(endpoint, route_id)
        db.session.delete(model)
        self.route_health.clear(endpoint.id, model.id)
        self._stale(endpoint)
        db.session.commit()
        return self.route_catalog(server)

    @staticmethod
    def _is_preserved_postgresql(server):
        endpoint = getattr(server, 'endpoint_profile', None)
        from pgadmin.cdeadmin.providers.postgresql.identity import (
            PROVIDER_ID, PROVIDER_VERSION, PROFILE_ID, PROFILE_VERSION)
        return (endpoint is not None and getattr(endpoint, 'provider_id', None) == PROVIDER_ID and
                (endpoint.provider_version is None or (
                    endpoint.provider_version == PROVIDER_VERSION and
                    endpoint.profile_id == PROFILE_ID and
                    endpoint.profile_version == PROFILE_VERSION)))

    @staticmethod
    def _managed_endpoint(server):
        endpoint = getattr(server, 'endpoint_profile', None)
        if endpoint is None or endpoint.provider_version is None:
            raise EndpointRegistrationError(
                'server is not a provider-managed endpoint'
            )
        return endpoint, registration_profile(endpoint.profile_id)

    @staticmethod
    def _require_database_target_management(profile):
        targeting = profile.get('database_targeting', {})
        if 'form_contract' not in profile:
            raise EndpointRegistrationError(
                'the endpoint does not support database target management'
            )
        return targeting

    @staticmethod
    def _database_target_input(data):
        if not isinstance(data, dict):
            raise EndpointRegistrationError(
                'database target input must be an object'
            )
        database = data.get('database')
        if isinstance(database, (int, float)) and not isinstance(
            database, bool
        ):
            database = str(database)
        if not isinstance(database, str) or not database.strip():
            raise EndpointRegistrationError(
                'database target must not be empty'
            )
        database = database.strip()
        if len(database) > 4096 or any(
            character in database for character in ('\x00', '\r', '\n')
        ):
            raise EndpointRegistrationError(
                'database target is invalid'
            )
        display_name = data.get('display_name')
        if display_name is None:
            display_name = database.rsplit('/', 1)[-1]
        if not isinstance(display_name, str) or not display_name.strip() or (
            len(display_name.strip()) > 256
        ):
            raise EndpointRegistrationError(
                'database target display name is invalid'
            )
        return database, display_name.strip()

    @staticmethod
    def _database_target_value(target):
        try:
            configuration = json.loads(target.configuration)
        except (TypeError, ValueError):
            configuration = {}
        return {
            'target_id': target.id,
            'display_name': target.display_name,
            'database': target.database,
            'configuration': configuration,
            'active': bool(target.active),
            'registration_credentials': bool(getattr(target, 'registration_credentials', False)),
            'registration_user': getattr(target, 'registration_user', None),
            'has_saved_registration_password': bool(getattr(target, 'registration_password', None)),
        }

    @staticmethod
    def _database_target_configuration(target):
        try:
            value = json.loads(getattr(target, 'configuration', '{}'))
        except (TypeError, ValueError):
            value = {}
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _database_form_values(profile, operation_id, data):
        """Validate exact provider database fields; never use a fallback."""
        if not isinstance(data, dict):
            raise EndpointRegistrationError(
                'database form input must be an object'
            )
        contract = profile['form_contract']['database']
        form = contract['forms'].get(operation_id)
        if form is None or not form.get('supported', True):
            raise EndpointRegistrationError(
                form.get('disabled_reason') if form else
                'provider database form is unavailable'
            )
        identity_fields = {'database', 'display_name', 'target_id'}
        fields = {
            field['field_id']: field for field in form['fields']
            if field['field_id'] not in identity_fields
        }
        unknown = set(data).difference(fields, identity_fields)
        if unknown:
            raise EndpointRegistrationError(
                'database form contains fields not owned by this provider: ' +
                ', '.join(sorted(unknown))
            )
        values = {}
        for field_id, field in fields.items():
            if not _form_field_is_visible(field, form, data):
                if data.get(field_id) not in (None, ''):
                    raise EndpointRegistrationError(
                        f'{field["label"]} is unavailable for this selection')
                continue
            value = data.get(field_id, field.get('default'))
            if field.get('required') and value in (None, ''):
                raise EndpointRegistrationError(
                    f'{field["label"]} must not be empty'
                )
            if value in (None, ''):
                continue
            control = field['control']
            if control == 'boolean' and not isinstance(value, bool):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be true or false'
                )
            if control == 'number' and (
                isinstance(value, bool) or not isinstance(value, (int, float))
            ):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be a number'
                )
            if control == 'number':
                if field.get('integer') is True:
                    if isinstance(value, float) and not value.is_integer():
                        raise EndpointRegistrationError(
                            f'{field["label"]} must be an integer')
                    value = int(value)
                minimum = field.get('minimum')
                maximum = field.get('maximum')
                if (
                    minimum is not None and value < minimum
                ) or (
                    maximum is not None and value > maximum
                ):
                    raise EndpointRegistrationError(
                        f'{field["label"]} is outside its admitted range'
                    )
            if control == 'json' and not isinstance(value, (dict, list)):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be structured JSON'
                )
            if control == 'select' and value not in {
                option['value'] for option in field.get('options', [])
            }:
                raise EndpointRegistrationError(
                    f'{field["label"]} is not an admitted option'
                )
            if isinstance(value, str) and (
                len(value) > 4096 or any(character in value for character in
                                         ('\x00', '\r', '\n'))
            ):
                raise EndpointRegistrationError(
                    f'{field["label"]} is invalid'
                )
            values[field_id] = value
        _validate_firebird_trap_selection(profile, values, inheritance=True)
        return values

    @staticmethod
    def _server_form_values(profile, operation_id, data):
        """Validate exact provider endpoint fields without a fallback."""
        if not isinstance(data, dict):
            raise EndpointRegistrationError(
                'server form input must be an object'
            )
        _validate_firebird_auth_selection(profile, data)
        form = profile['form_contract']['server']['forms'].get(operation_id)
        if form is None:
            raise EndpointRegistrationError(
                'provider server form is unavailable'
            )
        fields = {field['field_id']: field for field in form['fields']}
        unknown = set(data).difference(fields)
        if unknown:
            raise EndpointRegistrationError(
                'server form contains fields not owned by this provider: ' +
                ', '.join(sorted(unknown))
            )
        values = {}
        connection_fields = {
            field['field_id'] for field in profile.get('connection_fields', [])
        }
        for field_id, field in fields.items():
            if (operation_id == 'edit' and field_id not in data and
                    field_id in connection_fields):
                # Preserve existing options on partial edits; creation
                # defaults apply only when there is no existing route value.
                continue
            if not _form_field_is_visible(field, form, data):
                if data.get(field_id) not in (None, ''):
                    raise EndpointRegistrationError(
                        f'{field["label"]} is unavailable for this selection')
                continue
            value = data.get(field_id, field.get('default'))
            if field.get('required') and value in (None, ''):
                raise EndpointRegistrationError(
                    f'{field["label"]} must not be empty'
                )
            if value in (None, ''):
                continue
            control = field['control']
            if control == 'boolean' and not isinstance(value, bool):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be true or false'
                )
            if control == 'number' and (
                isinstance(value, bool) or not isinstance(value, (int, float))
            ):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be a number'
                )
            if control == 'number' and field.get('integer') is True:
                if isinstance(value, float) and not value.is_integer():
                    raise EndpointRegistrationError(
                        f'{field["label"]} must be an integer')
                value = int(value)
            if control == 'number' and (
                (field.get('minimum') is not None and
                 value < field['minimum']) or
                (field.get('maximum') is not None and
                 value > field['maximum'])
            ):
                raise EndpointRegistrationError(
                    f'{field["label"]} is outside its admitted range'
                )
            if control == 'json' and not isinstance(value, (dict, list)):
                raise EndpointRegistrationError(
                    f'{field["label"]} must be structured JSON'
                )
            if control == 'select' and value not in {
                option['value'] for option in field.get('options', [])
            }:
                raise EndpointRegistrationError(
                    f'{field["label"]} is not an admitted option'
                )
            # Firebird native text has already passed its exact grammar and
            # 16-KiB UTF-8 limit above; it is intentionally multiline. Do not
            # relax the single-line rules for unrelated provider fields.
            native_text = field_id == 'wire_config' and (
                profile.get('profile_id') or profile.get(
                    'form_contract', {}).get('profile_id')
            ) == 'firebird-native'
            if not native_text and isinstance(value, str) and (
                len(value) > 4096 or any(
                    character in value for character in ('\x00', '\r', '\n')
                )
            ):
                raise EndpointRegistrationError(
                    f'{field["label"]} is invalid'
                )
            values[field_id] = value
        _validate_firebird_trap_selection(profile, values)
        return values

    @classmethod
    def _remove_route_databases(cls, endpoint):
        for route_model in endpoint.routes:
            configuration = cls._route_configuration(route_model)
            if 'database' in configuration:
                configuration.pop('database')
                route_model.configuration = cls._encoded_route(configuration)

    @staticmethod
    def _unambiguous_database_target(endpoint, database):
        matches = [item for item in endpoint.database_targets
                   if item.database == database]
        if len(matches) > 1:
            raise EndpointRegistrationError(
                'multiple registrations use this filename; select the exact registration')
        return matches[0] if matches else None

    @staticmethod
    def _owned_database_target(endpoint, target_id):
        target_id = str(target_id or '')
        target = next((
            item for item in endpoint.database_targets
            if item.id == target_id
        ), None)
        if target is None:
            raise EndpointRegistrationError(
                'database target is unavailable'
            )
        return target

    def _verify_database_target(self, server, endpoint, profile, database,
                                database_options=None, credential_target=None):
        embedded = profile['route_kind'] == 'embedded_file'
        context = self._verification_context(endpoint, profile, embedded)
        candidates = self.route_health.candidates(
            endpoint.id, endpoint.routes
        )
        failures = []
        for route_model in candidates:
            route, _reference = self._route_and_reference(
                server, endpoint, profile, route_model=route_model,
                database_override=database,
                database_options=database_options,
                credential_target=credential_target,
            )
            try:
                self.provider_registry.resolve(
                    context
                ).instance.discover_endpoint({'route': route})
            except Exception as exc:
                detail = redact_text(str(exc)).strip()
                if detail and detail not in failures:
                    failures.append(detail)
                self.route_health.record_failure(endpoint.id, route_model.id)
                continue
            self.route_health.record_success(endpoint.id, route_model.id)
            return
        raise EndpointRegistrationError(
            'database target verification failed' + (
                f': {"; ".join(failures)}' if failures else ''
            )
        )

    @staticmethod
    def _owned_route(endpoint, route_id):
        route_id = str(route_id or '')
        model = next(
            (item for item in endpoint.routes if item.id == route_id), None
        )
        if model is None:
            raise EndpointRegistrationError(
                'endpoint route is unavailable'
            )
        return model

    @staticmethod
    def _route_configuration(model):
        try:
            value = json.loads(model.configuration)
        except (TypeError, ValueError) as exc:
            raise EndpointRegistrationError(
                'endpoint route configuration is invalid'
            ) from exc
        if not isinstance(value, dict):
            raise EndpointRegistrationError(
                'endpoint route configuration is invalid'
            )
        return value

    @staticmethod
    def _encoded_route(configuration):
        return json.dumps(
            configuration, sort_keys=True, separators=(',', ':')
        )

    @staticmethod
    def _validate_route_priority(priority, occupied):
        if isinstance(priority, bool) or not isinstance(priority, int) or (
            not 0 <= priority <= 100000
        ):
            raise EndpointRegistrationError(
                'endpoint route priority is invalid'
            )
        if priority in occupied:
            raise EndpointRegistrationError(
                'endpoint route priority is already in use'
            )

    @staticmethod
    def _validated_route(profile, data, existing=None):
        if not isinstance(data, dict):
            raise EndpointRegistrationError(
                'endpoint route input must be an object'
            )
        forbidden = {
            'credential_reference_id', 'credential_references',
            'principal_reference', 'password', 'secret',
        }
        if forbidden.intersection(data):
            raise EndpointRegistrationError(
                'endpoint route input cannot contain credentials'
            )
        _validate_firebird_auth_selection(profile, {
            'auth_plugin_list': data.get('cde_route_auth_plugin_list'),
            'trusted_auth': data.get('cde_route_trusted_auth'),
            'service_expected_database': data.get(
                'cde_route_service_expected_database')})
        result = provider_route_options(profile, data, existing)
        _validate_firebird_auth_selection(profile, result)
        _validate_firebird_trap_selection(profile, result)
        if profile.get('route_kind') == 'embedded_file':
            # A multi-database endpoint keeps filenames in its target catalog.
            # Editing its local runtime settings must not require restoring a
            # legacy route-level database. Attachments still require a target.
            needs_route_database = not profile.get(
                'database_targeting', {}).get('multiple')
            if not result.get('filesystem_root') or (
                    needs_route_database and not result.get('database')):
                raise EndpointRegistrationError(
                    'embedded endpoint route is incomplete'
                )
            return result
        if profile.get('database_targeting', {}).get('multiple'):
            if data.get('database') not in {None, ''}:
                raise EndpointRegistrationError(
                    'databases must be managed as endpoint database targets'
                )
            result.pop('database', None)
        for field in ('host', 'user', 'database'):
            if field in data:
                value = data[field]
                if value is not None and not isinstance(value, str):
                    raise EndpointRegistrationError(
                        f'endpoint route {field} must be text'
                    )
                if value in {None, ''}:
                    result.pop(field, None)
                else:
                    result[field] = value.strip()
        if 'port' in data:
            port = data['port']
            if isinstance(port, bool) or not isinstance(port, int) or (
                not 1 <= port <= 65535
            ):
                raise EndpointRegistrationError(
                    'endpoint route port is invalid'
                )
            result['port'] = port
        if not result.get('host') or not result.get('port'):
            raise EndpointRegistrationError(
                'endpoint route host and port are required'
            )
        return result

    @staticmethod
    def _stale(endpoint):
        runtime = endpoint.runtime_identity
        endpoint.profile_generation = str(uuid.uuid4())
        runtime.verification_state = 'stale'
        runtime.verified_runtime_family = None
        runtime.verified_runtime_version = None
        runtime.verification_evidence_reference = None
        runtime.verified_at = None

    def connect_postgresql_database(self, server, database_oid):
        """Connect one database of a preserved PostgreSQL server (the provider tree browses a database
        through the inherited connection manager, so one other than the server's own needs its own
        session). Raises ``EndpointRegistrationError`` when the server itself is not connected and
        ``RuntimeError`` carrying the driver's message when the database refuses the connection."""
        from pgadmin.utils.driver.registry import DriverRegistry
        manager = DriverRegistry.get('psycopg3').connection_manager(server.id)
        if not manager.connection().connected():
            raise EndpointRegistrationError(
                'Connect the server before connecting a database.')
        connection = manager.connection(did=database_oid, auto_reconnect=True)
        already_connected = connection.connected()
        if not already_connected:
            status, message = connection.connect()
            if not status:
                raise RuntimeError(str(message))
        return {'connected': True, 'already_connected': already_connected}

    def _postgresql_workspace(self, server, endpoint, database_target_id=Ellipsis):
        """Bridge a connected preserved PostgreSQL server to shared studios."""
        from pgadmin.cdeadmin.providers.postgresql.provider import (
            PROFILE_ID, PROFILE_VERSION, PROVIDER_ID, PROVIDER_VERSION,
        )
        from pgadmin.utils.driver.registry import DriverRegistry

        from pgadmin.cdeadmin.providers.postgresql.connection_target import database_oid
        try:
            selected_oid = database_oid(database_target_id)
        except ValueError as exc:
            raise EndpointRegistrationError(str(exc)) from None
        manager = DriverRegistry.get('psycopg3').connection_manager(server.id)
        connection = manager.connection(did=selected_oid) if selected_oid is not None else manager.connection()
        if not connection.connected():
            raise EndpointRegistrationError(
                'PostgreSQL must be connected before opening shared studios'
                if selected_oid is None else
                'This database is not connected. Use Connect database… on it '
                'first.'
            )
        from pgadmin.cdeadmin.providers.postgresql.support_policy import (
            admission_error, public_version,
        )
        native_version = manager.version
        observed = public_version(native_version)
        # Owner decision 2026-11-08: admit the versions the PostgreSQL
        # project supports, not only the tested profile version.
        refusal = admission_error(native_version)
        if refusal is not None:
            raise EndpointRegistrationError(refusal)
        identity = {
            'endpoint_id': endpoint.id,
            'endpoint_mode': 'legacy_native',
            'experience_family': 'postgresql',
            'provider_id': PROVIDER_ID,
            'provider_version': PROVIDER_VERSION,
            'profile_id': PROFILE_ID,
            'profile_version': PROFILE_VERSION,
            'target_adapter_id': 'legacy-pgadmin-server',
            'target_adapter_version': PROVIDER_VERSION,
            'pool_namespace': endpoint.pool_namespace,
            'session_namespace': endpoint.session_namespace,
            'cache_namespace': endpoint.cache_namespace,
            'diagnostic_namespace': endpoint.diagnostic_namespace,
            'declared_runtime_family': 'postgresql',
            'verified_runtime_family': 'postgresql',
            'verified_runtime_version': observed,
            'runtime_verification_state': 'verified',
            'runtime_evidence_reference': 'preserved-postgresql-connection',
        }
        if selected_oid is not None:
            for namespace in ('cache_namespace', 'session_namespace'):
                identity[namespace] = str(uuid.uuid5(uuid.UUID(identity[namespace]),
                                                    f'postgresql-database:{selected_oid}'))
        # The provider tree follows the inherited "Show system objects"
        # preference (M3, 2026-11-11). Listings are cached per namespace,
        # so each state of the preference has a cache of its own.
        from pgadmin.cdeadmin.providers.postgresql.provider import (
            PostgreSQLProvider,
        )
        if PostgreSQLProvider._show_system_objects():
            identity['cache_namespace'] = str(uuid.uuid5(
                uuid.UUID(identity['cache_namespace']),
                'postgresql-system-objects'))
        identity_context = EndpointContext.from_identity(identity)
        admitted_permissions = self.provider_registry.admitted_permissions(
            identity_context
        )
        context = EndpointContext.from_identity(
            identity,
            effective_permissions=WORKSPACE_PERMISSIONS.intersection(
                admitted_permissions
            ),
        )
        binding = self.provider_registry.resolve(context)
        provider_identity = dict(binding.manifest['identity'])
        route = {
            'route_id': f'postgresql-server:{server.id}',
            'server_id': server.id,
            'principal_reference': f'user:{server.user_id}',
        }
        if selected_oid is not None:
            route['database_id'] = selected_oid
        endpoint_payload = {
            'identity': provider_identity, 'endpoint_id': endpoint.id,
            'mode': 'legacy_native',
            'declared_runtime': {
                'engine_id': 'postgresql', 'version': observed,
            },
            'verified_runtime': {
                'engine_id': 'postgresql', 'version': observed,
                'verification_state': 'verified',
                'evidence_reference': 'preserved-postgresql-connection',
            },
            'route': route,
            'capability_generation': endpoint.cache_namespace,
            'extensions': {},
        }
        root_resource = {
            'identity': provider_identity, 'endpoint_id': endpoint.id,
            'resource_id': f'endpoint:{endpoint.id}',
            'identity_kind': 'cdeadmin-endpoint-id',
            'resource_kind': 'server', 'model_family': 'relational',
            'display_name': server.name, 'parent_resource_id': None,
            'display_path': [server.name],
            'authority_path': ['postgresql', 'endpoint', endpoint.id],
            'is_virtual': True, 'generation': endpoint.cache_namespace,
            'capability_ids': [],
            'extensions': {'postgresql': {
                'child_kind': 'database', 'server_id': server.id,
            }},
        }
        return context, endpoint_payload, root_resource

    @staticmethod
    def _database_route_options(profile, configuration):
        """Resolve only inheritance choices declared by this provider's form.

        Keep the saved choice intact so future attachments can follow changes
        to the parent profile. Native-default overrides are not inheritance.
        """
        fields = (profile.get('form_contract', {}).get('database', {}).get(
            'forms', {}).get('connect', {}).get('fields', [])
            if isinstance(profile, dict) else [])
        inherited = set()
        field_ids = {field['field_id'] for field in fields}
        for field in fields:
            marker = field.get('inherit_server_value')
            group = field.get('inherit_server_fields', [])
            if not isinstance(group, list) or any(
                    not isinstance(name, str) or name not in field_ids
                    for name in group):
                raise EndpointRegistrationError(
                    'provider form inheritance group is invalid')
            if marker is not None and configuration.get(
                    field['field_id'], field.get('default')) == marker:
                inherited.add(field['field_id'])
                inherited.update(group)
        return {
            key: value for key, value in configuration.items()
            if key not in inherited
        }

    def _route_and_reference(
        self, server, endpoint, profile=True, requires_secret=None,
        route_model=None, database_override=Ellipsis,
        database_options=None, principal_override=Ellipsis, credential_target=None,
    ):
        if requires_secret is not None:
            profile = requires_secret
        route_model = route_model or min(
            endpoint.routes, key=lambda item: (item.priority, item.id),
            default=None,
        )
        if route_model is None:
            raise EndpointRegistrationError(
                'endpoint route or credential reference is unavailable'
            )
        route = json.loads(route_model.configuration)
        extension = getattr(endpoint, 'extension_profile', None)
        if extension is not None and extension.schema_reference == 'cdeadmin.mysql-recovery-registration.v1':
            bound = json.loads(extension.profile_data)['binding']
            if (endpoint.profile_id != 'mysql-native' or bound.get('owner') != server.user_id or
                    bound.get('endpoint_id') != endpoint.id or route.get('mysql_recovery_binding') != bound or
                    route.get('host') != 'managed-recovery.invalid' or route.get('port') != 3306 or
                    route.get('unix_socket') or route.get('failover')):
                raise EndpointRegistrationError('Managed recovery registration requires its reviewed private transport; network failover is unavailable')
        if credential_target is None and database_override is Ellipsis:
            credential_target = next((item for item in getattr(
                endpoint, 'database_targets', ()) if item.active), None)
        registration_secret = secret_model(credential_target)
        principal_key = ((endpoint.id, credential_target.id)
                         if registration_secret else getattr(endpoint, 'id', None))
        if principal_override is Ellipsis:
            with self._principal_lock:
                principal_override = self._principal_overrides.get(principal_key)
        if registration_secret:
            route['user'] = credential_target.registration_user
            route['trusted_auth'] = False
        if principal_override:
            route['user'] = principal_override
        if database_override is not Ellipsis:
            if database_override is None:
                route.pop('database', None)
                route.pop('database_target_id', None)
            else:
                route['database'] = database_override
                if credential_target is not None and getattr(
                    credential_target, 'id', None
                ):
                    route['database_target_id'] = credential_target.id
                route.update(self._database_route_options(
                    profile, database_options or {}))
        elif isinstance(profile, dict):
            active = next((
                item for item in getattr(endpoint, 'database_targets', [])
                if item.active
            ), None)
            if active is not None:
                route['database'] = active.database
                route['database_target_id'] = active.id
                route.update(self._database_route_options(
                    profile, self._database_target_configuration(active)))
            # Older CDEadmin demo/profile registrations can retain their
            # database directly on the route.  Preserve that value until the
            # user explicitly disconnects it or converts it to a retained
            # database target.  Server-scope routes already have no database.
        route['route_id'] = route_model.id
        if isinstance(profile, dict):
            target_key = profile.get('database_targeting', {}).get(
                'route_key', 'database')
            if target_key != 'database':
                database = route.pop('database', None)
                route.pop('database_target_id', None)
                if target_key is not None:
                    if database is not None:
                        route[target_key] = database
                    elif database_override is None:
                        route.pop(target_key, None)
        if isinstance(profile, dict) and profile.get('secret_fields'):
            fields = active_secret_fields(profile, route)
            models = {
                item.secret_kind: item
                for item in endpoint.secret_references
            }
            if registration_secret:
                models['database_password'] = registration_secret
            present = None if registration_secret else route.get('credential_kinds')
            if present is not None and (
                not isinstance(present, list) or not all(
                    isinstance(item, str) for item in present
                )
            ):
                raise EndpointRegistrationError(
                    'endpoint credential-kind presence is invalid'
                )
            if not present:
                # No record of which credentials were supplied (an unverified
                # or prompt-for-password registration, or legacy endpoint):
                # reference rows exist for every declared field, and only an
                # active primary or required credential can be supplied.
                # Passwordless/trusted-auth routes deactivate primary/required
                # fields in active_secret_fields.
                models = {
                    kind: model for kind, model in models.items()
                    if any(field['secret_kind'] == kind and (
                        field['primary'] or field['required'])
                        for field in fields)
                }
            else:
                models = {
                    kind: model for kind, model in models.items()
                    if kind in present
                }
            missing = [
                field['secret_kind'] for field in fields
                if field['required'] and field['secret_kind'] not in models
            ]
            if missing:
                raise EndpointRegistrationError(
                    'endpoint credential references are unavailable: ' +
                    ', '.join(missing)
                )
            references = {}
            for field in fields:
                model = models.get(field['secret_kind'])
                if model is None:
                    continue
                reference = self._bind_reference(server, endpoint, model)
                references[field['secret_kind']] = reference
            route['credential_references'] = {
                kind: reference.reference_id
                for kind, reference in references.items()
            }
            primary_fields = [field for field in fields if field['primary']]
            if len(primary_fields) > 1:
                raise EndpointRegistrationError(
                    'authentication mechanism selected multiple primary '
                    'credentials'
                )
            primary_field = next(
                iter(primary_fields),
                next((field for field in fields if field['required']), None),
            )
            if primary_field is None:
                primary_field = next(iter(fields), None)
            if primary_field is None:
                route.pop('credential_references', None)
                return route, None
            primary = references.get(primary_field['secret_kind'])
            if primary is None:
                if references:
                    route['principal_reference'] = f'user:{server.user_id}'
                return route, None
            route.update({
                'credential_reference_id': primary.reference_id,
                'credential_kind': primary.secret_kind,
                'principal_reference': f'user:{server.user_id}',
            })
            return route, primary
        if isinstance(profile, dict):
            auth_kind = route.get('auth_kind', 'none')
            requires_secret = profile.get('requires_secret', True) or (
                auth_kind in {'basic', 'bearer'}
            ) or (
                profile.get('supports_secret', False) and
                bool(route.get('username'))
            )
        else:
            requires_secret = bool(profile)
            auth_kind = route.get('auth_kind', 'none')
        secret_kind = (
            'api_token' if auth_kind == 'bearer' else 'database_password'
        )
        reference_model = next(
            (
                item for item in endpoint.secret_references
                if item.secret_kind == secret_kind
            ),
            None,
        )
        if requires_secret and reference_model is None:
            raise EndpointRegistrationError(
                'endpoint route or credential reference is unavailable'
            )
        if not requires_secret:
            return route, None
        reference = self._bind_reference(
            server, endpoint, reference_model
        )
        route.update({
            'route_id': route_model.id,
            'credential_reference_id': reference.reference_id,
            'principal_reference': f'user:{server.user_id}',
        })
        if reference.secret_kind != 'database_password':
            route['credential_kind'] = reference.secret_kind
        return route, reference

    def _bind_reference(self, server, endpoint, reference_model):
        reference = SecretReference(
            reference_id=reference_model.id,
            endpoint_id=endpoint.id,
            endpoint_mode=endpoint.endpoint_mode,
            secret_kind=reference_model.secret_kind,
            storage_kind=reference_model.storage_kind,
            resolver_id=RESOLVER_ID,
            locator=reference_model.secret_reference,
            allowed_purposes=frozenset({
                'connect', 'administer', 'provider_tool',
            }),
            authority_scope='legacy_engine_auth',
        )
        self.security_service.secrets.register_reference(reference)
        return reference

    def _verification_context(self, endpoint, profile, embedded):
        """A verification context: what the profile needs plus what the
        provider's manifest requires of every context (FoundationDB reads
        its cluster file, so it requires the filesystem)."""
        permissions = verification_permissions(profile, embedded)
        probe = self._context(endpoint, permissions)
        lookup = getattr(self.provider_registry, 'required_permissions', None)
        required = (frozenset(lookup(probe)) if callable(lookup)
                    else frozenset())
        if required.difference(permissions):
            return self._context(endpoint, permissions | required)
        return probe

    @staticmethod
    def _context(endpoint, permissions):
        runtime = endpoint.runtime_identity
        identity = {
            'endpoint_id': endpoint.id,
            'endpoint_mode': endpoint.endpoint_mode,
            'experience_family': endpoint.experience_family,
            'provider_id': endpoint.provider_id,
            'provider_version': endpoint.provider_version,
            'profile_id': endpoint.profile_id,
            'profile_version': endpoint.profile_version,
            'target_adapter_id': endpoint.target_adapter_id,
            'target_adapter_version': endpoint.target_adapter_version,
            'pool_namespace': endpoint.pool_namespace,
            'session_namespace': endpoint.session_namespace,
            'cache_namespace': endpoint.cache_namespace,
            'diagnostic_namespace': endpoint.diagnostic_namespace,
            'declared_runtime_family': runtime.declared_runtime_family,
            'verified_runtime_family': getattr(
                runtime, 'verified_runtime_family', None
            ),
            'verified_runtime_version': getattr(
                runtime, 'verified_runtime_version', None
            ),
            'runtime_verification_state': runtime.verification_state,
            'runtime_evidence_reference': (
                getattr(runtime, 'verification_evidence_reference', None)
            ),
            'runtime_identity_generation': getattr(
                endpoint, 'profile_generation', None
            ),
        }
        return EndpointContext.from_identity(
            identity, effective_permissions=permissions
        )

    @staticmethod
    def _record_verification(
        endpoint, state, family=None, version=None, evidence=None
    ):
        from pgadmin.model import db

        runtime = endpoint.runtime_identity
        runtime.verification_state = state
        runtime.verified_runtime_family = family
        runtime.verified_runtime_version = version
        runtime.verification_evidence_reference = evidence
        runtime.verified_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            if state == 'verified' else None
        )
        db.session.commit()
        # Foundation F2: tell the connection state service (never raises).
        from pgadmin.cdeadmin.connection_state.runtime import (
            report_verification,
        )
        report_verification(endpoint, state)


@contextmanager
def _empty_context():
    yield


def init_app(app, provider_registry, security_service):
    existing = app.extensions.get(APP_EXTENSION_KEY)
    if existing is not None:
        return existing
    service = EndpointService(provider_registry, security_service)
    app.extensions[APP_EXTENSION_KEY] = service
    return service


def service_for_app(app):
    try:
        return app.extensions[APP_EXTENSION_KEY]
    except (AttributeError, KeyError) as exc:
        raise EndpointRegistrationError(
            'ScratchBird Studio endpoint service is not initialized'
        ) from exc
