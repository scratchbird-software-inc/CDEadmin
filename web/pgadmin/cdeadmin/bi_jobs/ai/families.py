##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provider families: how to talk to one kind of model API (owner direction 2026-12-02: support the popular models, user-configurable, and survive changes to the individual APIs).

A *family* is a protocol, written as ``name@version``.  A provider record (``registry``) names the family it speaks, so:

* a provider that is wire-compatible with a known API (Kimi and many others speak the OpenAI chat protocol) is just a record: base address, models, family;
* when an API changes in a way that breaks a family, a new version is added beside the old one (``openai.chat@2``) and records are moved to it one by one;
  records pinned to the old version keep working until the provider retires it.

A family is pure: it builds a request (path, headers without the key, JSON body) and parses a response; it never opens a connection, never holds a key and never logs.  The key
is added by ``authorize`` at the last moment, by the transport's caller.  Nothing here puts job data in a request: the caller supplies the text.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

MAX_ERROR_TEXT = 300


class AiFamilyError(ValueError):
    """An unknown family, or a response this family cannot read."""


@dataclass
class Call:
    path: str
    headers: dict
    body: dict


@dataclass
class Reply:
    text: str = ''
    stop: str = ''
    usage: dict = field(default_factory=dict)
    refused: bool = False          # the provider declined to answer
    truncated: bool = False        # the answer was cut at the token limit
    error: str = ''                # a provider error, in short plain words (never the key, never more than MAX_ERROR_TEXT characters)


def _short(value: Any) -> str:
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    return text[:MAX_ERROR_TEXT]


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


@dataclass(frozen=True)
class Family:
    id: str
    label: str
    needs_key: bool
    build: Callable[..., Call]
    authorize: Callable[[dict, str], dict]
    parse: Callable[[int, Any], Reply]


# -- Anthropic Messages -------------------------------------------------------------------------------------------------------------------------
def _anthropic_build(model: str, system: str, user: str, *, max_tokens: int, options: Mapping) -> Call:
    """``POST /v1/messages``.  Current models take no sampling parameters, no prefill and no thinking switch (thinking is on and adaptive), so none is sent; effort is the one control."""
    body: dict[str, Any] = {'model': model, 'max_tokens': max_tokens, 'system': system, 'messages': [{'role': 'user', 'content': user}]}
    headers = {'content-type': 'application/json', 'anthropic-version': '2023-06-01'}
    effort = options.get('effort')
    if effort in ('low', 'medium', 'high', 'xhigh', 'max'):
        body['output_config'] = {'effort': effort}
    if options.get('refusal_fallback'):                              # a safety decline is re-run on the fallback model inside the same call
        headers['anthropic-beta'] = 'server-side-fallback-2026-07-01'
        body['fallbacks'] = 'default'
    return Call('/v1/messages', headers, body)


def _anthropic_parse(status: int, payload: Any) -> Reply:
    p = _dict(payload)
    if status >= 400 or p.get('type') == 'error':
        return Reply(error=_short(_dict(p.get('error')).get('message') or f'HTTP {status}'))
    text = ''.join(b.get('text', '') for b in p.get('content') or [] if isinstance(b, dict) and b.get('type') == 'text')
    stop = str(p.get('stop_reason') or '')
    usage = _dict(p.get('usage'))
    return Reply(text=text, stop=stop, refused=stop == 'refusal', truncated=stop == 'max_tokens',
                 usage={'input': usage.get('input_tokens'), 'output': usage.get('output_tokens')})


# -- OpenAI chat completions (and every provider that speaks it: Kimi, many hosted and local servers) -----------------------------------------------
def _openai_chat_build(model: str, system: str, user: str, *, max_tokens: int, options: Mapping) -> Call:
    body: dict[str, Any] = {'model': model, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    body['max_completion_tokens' if options.get('token_field') == 'max_completion_tokens' else 'max_tokens'] = max_tokens
    if options.get('json_mode', True):
        body['response_format'] = {'type': 'json_object'}
    return Call('/chat/completions', {'content-type': 'application/json'}, body)


def _openai_chat_parse(status: int, payload: Any) -> Reply:
    p = _dict(payload)
    if status >= 400 or 'error' in p:
        err = p.get('error')
        return Reply(error=_short(_dict(err).get('message') if isinstance(err, dict) else err or f'HTTP {status}'))
    choice = _dict((p.get('choices') or [{}])[0] if p.get('choices') else {})
    message = _dict(choice.get('message'))
    stop = str(choice.get('finish_reason') or '')
    usage = _dict(p.get('usage'))
    return Reply(text=str(message.get('content') or ''), stop=stop, refused=bool(message.get('refusal')) or stop == 'content_filter', truncated=stop == 'length',
                 usage={'input': usage.get('prompt_tokens'), 'output': usage.get('completion_tokens')})


# -- OpenAI Responses (Codex and the newer OpenAI models) -----------------------------------------------------------------------------------------------
def _openai_responses_build(model: str, system: str, user: str, *, max_tokens: int, options: Mapping) -> Call:
    body: dict[str, Any] = {'model': model, 'instructions': system, 'input': user, 'max_output_tokens': max_tokens, 'store': False}
    if options.get('json_mode', True):
        body['text'] = {'format': {'type': 'json_object'}}
    return Call('/responses', {'content-type': 'application/json'}, body)


def _openai_responses_parse(status: int, payload: Any) -> Reply:
    p = _dict(payload)
    if status >= 400 or p.get('error'):
        err = p.get('error')
        return Reply(error=_short(_dict(err).get('message') if isinstance(err, dict) else err or f'HTTP {status}'))
    text, refused = '', False
    for item in p.get('output') or []:
        for part in _dict(item).get('content') or []:
            part = _dict(part)
            if part.get('type') == 'output_text':
                text += str(part.get('text') or '')
            elif part.get('type') == 'refusal':
                refused = True
    details = _dict(p.get('incomplete_details'))
    usage = _dict(p.get('usage'))
    return Reply(text=text, stop=str(p.get('status') or ''), refused=refused, truncated=details.get('reason') == 'max_output_tokens',
                 usage={'input': usage.get('input_tokens'), 'output': usage.get('output_tokens')})


# -- Google Gemini generateContent ---------------------------------------------------------------------------------------------------------------------------
def _gemini_build(model: str, system: str, user: str, *, max_tokens: int, options: Mapping) -> Call:
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}', model):
        raise AiFamilyError('the model name is not valid')
    body: dict[str, Any] = {'systemInstruction': {'parts': [{'text': system}]}, 'contents': [{'role': 'user', 'parts': [{'text': user}]}],
                            'generationConfig': {'maxOutputTokens': max_tokens}}
    if options.get('json_mode', True):
        body['generationConfig']['responseMimeType'] = 'application/json'
    return Call(f'/v1beta/models/{model}:generateContent', {'content-type': 'application/json'}, body)


def _gemini_parse(status: int, payload: Any) -> Reply:
    p = _dict(payload)
    if status >= 400 or 'error' in p:
        return Reply(error=_short(_dict(p.get('error')).get('message') or f'HTTP {status}'))
    feedback = _dict(p.get('promptFeedback'))
    candidate = _dict((p.get('candidates') or [{}])[0] if p.get('candidates') else {})
    stop = str(candidate.get('finishReason') or '')
    text = ''.join(str(_dict(part).get('text') or '') for part in _dict(candidate.get('content')).get('parts') or [])
    usage = _dict(p.get('usageMetadata'))
    return Reply(text=text, stop=stop, refused=bool(feedback.get('blockReason')) or stop in ('SAFETY', 'PROHIBITED_CONTENT', 'BLOCKLIST'), truncated=stop == 'MAX_TOKENS',
                 usage={'input': usage.get('promptTokenCount'), 'output': usage.get('candidatesTokenCount')})


# -- Ollama (a model run locally) -----------------------------------------------------------------------------------------------------------------------------
def _ollama_build(model: str, system: str, user: str, *, max_tokens: int, options: Mapping) -> Call:
    body: dict[str, Any] = {'model': model, 'stream': False, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
                            'options': {'num_predict': max_tokens}}
    if options.get('json_mode', True):
        body['format'] = 'json'
    return Call('/api/chat', {'content-type': 'application/json'}, body)


def _ollama_parse(status: int, payload: Any) -> Reply:
    p = _dict(payload)
    if status >= 400 or 'error' in p:
        return Reply(error=_short(p.get('error') or f'HTTP {status}'))
    stop = str(p.get('done_reason') or '')
    return Reply(text=str(_dict(p.get('message')).get('content') or ''), stop=stop, truncated=stop == 'length',
                 usage={'input': p.get('prompt_eval_count'), 'output': p.get('eval_count')})


def _bearer(headers: dict, key: str) -> dict:
    return {**headers, 'authorization': f'Bearer {key}'}


FAMILIES: dict[str, Family] = {f.id: f for f in (
    Family('anthropic.messages@1', 'Anthropic Messages', True, _anthropic_build, lambda h, k: {**h, 'x-api-key': k}, _anthropic_parse),
    Family('openai.chat@1', 'OpenAI chat completions (and compatible)', True, _openai_chat_build, _bearer, _openai_chat_parse),
    Family('openai.responses@1', 'OpenAI Responses', True, _openai_responses_build, _bearer, _openai_responses_parse),
    Family('gemini.generate@1', 'Google Gemini generateContent', True, _gemini_build, lambda h, k: {**h, 'x-goog-api-key': k}, _gemini_parse),
    Family('ollama.chat@1', 'Ollama (local)', False, _ollama_build, lambda h, k: dict(h), _ollama_parse),
)}


def family(family_id: str) -> Family:
    """The family of a provider record.  An unknown one is an error that names the known ones (a record is never guessed onto a family)."""
    found = FAMILIES.get(str(family_id))
    if found is None:
        raise AiFamilyError(f'unknown provider family {str(family_id)[:60]!r}; known: {", ".join(sorted(FAMILIES))}')
    return found


def read_json(raw: bytes) -> Any:
    """The JSON of a response body, or ``None`` when it is not JSON (a proxy's HTML page, an empty answer)."""
    try:
        return json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None
