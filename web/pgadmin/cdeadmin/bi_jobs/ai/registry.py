##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provider records and the host policy (owner direction 2026-12-02: user-configurable providers; the server decides where it may call).

A provider record is data: ``{id, label, family, base_url, models, default_model, headers, timeout, max_tokens, options}``.  It never holds a key (a key is given with each request and is
never stored).  Built-in records cover the common providers; a user may add their own.  *Where* the server may connect is not up to a user: AI is off until the administrator sets
``CDEADMIN_BI_AI_ENABLED``; the hosts of the built-in records are allowed then; any other host (a company gateway, a local model) must be listed by the administrator in
``CDEADMIN_BI_AI_HOSTS`` (``{host: {port, scheme, allow_private}}``), and only a listed host may resolve to a private address.  A record on a host that is not allowed is kept but shown as
unavailable, with the reason.
"""

from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import urlsplit

from ..errors import BIJobError
from .families import FAMILIES, AiFamilyError, family

SLUG = re.compile(r'^[a-z][a-z0-9_-]{1,39}$')
MODEL = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$')
FORBIDDEN_HEADERS = frozenset({'authorization', 'x-api-key', 'x-goog-api-key', 'cookie', 'set-cookie', 'host', 'content-length', 'content-type', 'proxy-authorization'})
MAX_MODELS, MAX_HEADERS, MAX_PROVIDERS_PER_USER = 20, 8, 12
# models whose answers can be re-run on a fallback model when a safety classifier declines (Anthropic server-side fallbacks); others get none
ANTHROPIC_FALLBACK_MODELS = frozenset({'claude-fable-5-2', 'claude-fable-5-1', 'claude-opus-5-5', 'claude-opus-5', 'claude-sonnet-5-5'})

BUILTIN = (
    {'id': 'anthropic', 'label': 'Anthropic Claude', 'family': 'anthropic.messages@1', 'base_url': 'https://api.anthropic.com',
     'models': ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5'], 'default_model': 'claude-opus-5-5', 'options': {'refusal_fallback': True}},
    {'id': 'openai', 'label': 'OpenAI (chat completions)', 'family': 'openai.chat@1', 'base_url': 'https://api.openai.com/v1', 'models': [], 'default_model': ''},
    {'id': 'openai-responses', 'label': 'OpenAI Responses (Codex)', 'family': 'openai.responses@1', 'base_url': 'https://api.openai.com/v1', 'models': [], 'default_model': ''},
    {'id': 'kimi', 'label': 'Moonshot Kimi', 'family': 'openai.chat@1', 'base_url': 'https://api.moonshot.ai/v1', 'models': [], 'default_model': ''},
    {'id': 'gemini', 'label': 'Google Gemini', 'family': 'gemini.generate@1', 'base_url': 'https://generativelanguage.googleapis.com', 'models': [], 'default_model': ''},
    {'id': 'ollama', 'label': 'Ollama (local)', 'family': 'ollama.chat@1', 'base_url': 'http://localhost:11434', 'models': [], 'default_model': ''},
)
BUILTIN_HOSTS = {'api.anthropic.com': 443, 'api.openai.com': 443, 'api.moonshot.ai': 443, 'generativelanguage.googleapis.com': 443}      # allowed when AI is on


def endpoint_of(record: Mapping) -> tuple[str, str, int, str]:
    """``(scheme, host, port, path prefix)`` of a record's base address."""
    parts = urlsplit(record['base_url'])
    scheme = parts.scheme
    return scheme, (parts.hostname or '').lower().rstrip('.'), parts.port or (443 if scheme == 'https' else 80), parts.path.rstrip('/')


def validate_provider(raw: Any) -> dict:
    """Normalise a provider record.  A key, a credential in the address or an unknown family is refused."""
    if not isinstance(raw, Mapping):
        raise BIJobError('a provider must be an object', path='provider')
    if any(k in raw for k in ('key', 'api_key', 'secret', 'token', 'password')):
        raise BIJobError('a provider holds no key: a key is given with each request and never stored', path='provider')
    slug = str(raw.get('id') or '').strip()
    if not SLUG.match(slug):
        raise BIJobError('a provider id is 2 to 40 characters: a-z, 0-9, dash or underscore, starting with a letter', path='provider.id')
    label = str(raw.get('label') or slug).strip()[:80]
    try:
        family(raw.get('family'))
    except AiFamilyError as exc:
        raise BIJobError(str(exc), path='provider.family') from None
    url = str(raw.get('base_url') or '').strip()
    parts = urlsplit(url)
    if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise BIJobError('the base address is an http or https address with no credentials, query or fragment', path='provider.base_url')
    models = [str(m).strip() for m in (raw.get('models') or []) if str(m).strip()]
    if len(models) > MAX_MODELS or any(not MODEL.match(m) for m in models):
        raise BIJobError(f'models are at most {MAX_MODELS} model names', path='provider.models')
    default = str(raw.get('default_model') or (models[0] if models else '')).strip()
    if default and not MODEL.match(default):
        raise BIJobError('the default model is not a valid model name', path='provider.default_model')
    headers = raw.get('headers') or {}
    if not isinstance(headers, Mapping) or len(headers) > MAX_HEADERS or any(
            not re.fullmatch(r'[A-Za-z0-9-]{1,40}', str(k)) or str(k).lower() in FORBIDDEN_HEADERS or len(str(v)) > 200 or any(c in str(v) for c in '\r\n') for k, v in headers.items()):
        raise BIJobError('headers are a few plain, non-secret headers (not authorization, cookie or content type)', path='provider.headers')
    timeout, max_tokens = raw.get('timeout', 60), raw.get('max_tokens', 4096)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not (5 <= timeout <= 120):
        raise BIJobError('timeout is 5 to 120 seconds', path='provider.timeout')
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or not (256 <= max_tokens <= 32768):
        raise BIJobError('max_tokens is 256 to 32768', path='provider.max_tokens')
    options = raw.get('options') or {}
    if not isinstance(options, Mapping) or set(options) - {'effort', 'json_mode', 'token_field', 'refusal_fallback'}:
        raise BIJobError('options are effort, json_mode, token_field and refusal_fallback', path='provider.options')
    return {'id': slug, 'label': label, 'family': raw['family'], 'base_url': url.rstrip('/'), 'models': models, 'default_model': default,
            'headers': {str(k): str(v) for k, v in headers.items()}, 'timeout': timeout, 'max_tokens': max_tokens, 'options': dict(options)}


class HostPolicy:
    """Where the server may connect.  Built from the application configuration; a user cannot change it."""

    def __init__(self, enabled: bool = False, hosts: Mapping | None = None):
        self.enabled = bool(enabled)
        self.hosts: dict[str, dict] = {}
        for name, entry in (hosts or {}).items():
            entry = entry if isinstance(entry, Mapping) else {}
            scheme = entry.get('scheme', 'https')
            allow_private = bool(entry.get('allow_private', False))
            if scheme not in ('https', 'http') or (scheme == 'http' and not allow_private):
                continue                                              # plain http only ever to an address the administrator marked private
            self.hosts[str(name).lower().rstrip('.')] = {'port': int(entry.get('port', 443 if scheme == 'https' else 80)), 'scheme': scheme, 'allow_private': allow_private}

    def check(self, record: Mapping) -> tuple[bool, str | None, bool]:
        """``(allowed, reason, allow_private)`` for a record's address."""
        if not self.enabled:
            return False, 'AI drafting is switched off on this server. Ask your administrator to turn it on.', False
        scheme, host, port, _path = endpoint_of(record)
        listed = self.hosts.get(host)
        if listed is not None:
            if listed['scheme'] == scheme and listed['port'] == port:
                return True, None, listed['allow_private']
            return False, f'{host} is allowed only as {listed["scheme"]} on port {listed["port"]}.', False
        if scheme == 'https' and BUILTIN_HOSTS.get(host) == port:
            return True, None, False
        return False, f'The administrator has not allowed {host}: add it to CDEADMIN_BI_AI_HOSTS.', False


def builtin(provider_id: str) -> dict | None:
    for record in BUILTIN:
        if record['id'] == provider_id:
            return {**validate_provider(record)}
    return None


__all__ = ['BUILTIN', 'BUILTIN_HOSTS', 'HostPolicy', 'validate_provider', 'endpoint_of', 'builtin', 'FAMILIES', 'ANTHROPIC_FALLBACK_MODELS', 'MAX_PROVIDERS_PER_USER']
