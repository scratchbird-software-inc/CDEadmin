"""Provider families, provider records, the host policy and the transport (docs/ANALYTICS_MODULE.md AN-AI-01).  Pure: no database and no network."""
import socket

import pytest

from pgadmin.cdeadmin.bi_jobs.ai import families as fam
from pgadmin.cdeadmin.bi_jobs.ai.drafting import extract_object, scrub
from pgadmin.cdeadmin.bi_jobs.ai.registry import BUILTIN, HostPolicy, builtin, validate_provider
from pgadmin.cdeadmin.bi_jobs.ai.transport import AiTransport, AiTransportError
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError

SYSTEM, USER = 'sys prompt', 'user text'


def build(family_id, model='m', **options):
    return fam.family(family_id).build(model, SYSTEM, USER, max_tokens=1000, options=options)


# -- request shapes: one contract per family -----------------------------------------------------------------------------------------------------
def test_the_anthropic_request_has_no_sampling_prefill_or_thinking_switch_and_only_opts_into_fallbacks_and_effort():
    call = build('anthropic.messages@1', 'claude-opus-5-5')
    assert call.path == '/v1/messages' and call.headers == {'content-type': 'application/json', 'anthropic-version': '2023-06-01'}
    assert call.body == {'model': 'claude-opus-5-5', 'max_tokens': 1000, 'system': SYSTEM, 'messages': [{'role': 'user', 'content': USER}]}
    for gone in ('temperature', 'top_p', 'top_k', 'thinking', 'budget_tokens', 'tool_choice'):
        assert gone not in call.body                                                  # removed or rejected on the current models
    assert call.body['messages'][-1]['role'] == 'user'                                # no assistant prefill
    both = build('anthropic.messages@1', 'claude-opus-5-5', refusal_fallback=True, effort='high')
    assert both.headers['anthropic-beta'] == 'server-side-fallback-2026-07-01' and both.body['fallbacks'] == 'default' and both.body['output_config'] == {'effort': 'high'}
    assert 'output_config' not in build('anthropic.messages@1', effort='turbo').body


def test_the_other_families_build_the_requests_their_apis_document():
    chat = build('openai.chat@1', 'gpt-x')
    assert chat.path == '/chat/completions' and chat.body['messages'] == [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': USER}]
    assert chat.body['max_tokens'] == 1000 and chat.body['response_format'] == {'type': 'json_object'}
    newer = build('openai.chat@1', 'gpt-x', token_field='max_completion_tokens', json_mode=False)
    assert 'max_tokens' not in newer.body and newer.body['max_completion_tokens'] == 1000 and 'response_format' not in newer.body
    resp = build('openai.responses@1', 'codex-x')
    assert resp.path == '/responses' and resp.body == {'model': 'codex-x', 'instructions': SYSTEM, 'input': USER, 'max_output_tokens': 1000, 'store': False,
                                                       'text': {'format': {'type': 'json_object'}}}
    gem = build('gemini.generate@1', 'gemini-x')
    assert gem.path == '/v1beta/models/gemini-x:generateContent' and gem.body['systemInstruction'] == {'parts': [{'text': SYSTEM}]}
    assert gem.body['contents'] == [{'role': 'user', 'parts': [{'text': USER}]}] and gem.body['generationConfig'] == {'maxOutputTokens': 1000, 'responseMimeType': 'application/json'}
    with pytest.raises(fam.AiFamilyError):
        build('gemini.generate@1', 'bad/model?x=1')                                   # a model name cannot reshape the path
    oll = build('ollama.chat@1', 'llama-x')
    assert oll.path == '/api/chat' and oll.body['stream'] is False and oll.body['format'] == 'json' and oll.body['options'] == {'num_predict': 1000}


def test_the_key_is_added_only_by_authorize_and_where_each_provider_wants_it():
    base = {'content-type': 'application/json'}
    assert fam.family('anthropic.messages@1').authorize(base, 'K') == {**base, 'x-api-key': 'K'}
    assert fam.family('openai.chat@1').authorize(base, 'K') == {**base, 'authorization': 'Bearer K'}
    assert fam.family('openai.responses@1').authorize(base, 'K')['authorization'] == 'Bearer K'
    assert fam.family('gemini.generate@1').authorize(base, 'K') == {**base, 'x-goog-api-key': 'K'}
    assert fam.family('ollama.chat@1').authorize(base, 'K') == base and fam.family('ollama.chat@1').needs_key is False
    for family_id in fam.FAMILIES:
        call = build(family_id, 'claude-opus-5-5' if family_id.startswith('anthropic') else 'm')
        assert 'K' not in str(call.headers) + str(call.body)                          # a built request never contains a key


# -- responses ----------------------------------------------------------------------------------------------------------------------------------------
def test_each_family_reads_a_good_answer_a_refusal_a_cut_off_answer_and_an_error():
    cases = {
        'anthropic.messages@1': (
            {'content': [{'type': 'thinking', 'thinking': ''}, {'type': 'text', 'text': '{"a":1}'}], 'stop_reason': 'end_turn', 'usage': {'input_tokens': 5, 'output_tokens': 7}},
            {'content': [], 'stop_reason': 'refusal'}, {'content': [{'type': 'text', 'text': '{'}], 'stop_reason': 'max_tokens'},
            {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}}),
        'openai.chat@1': (
            {'choices': [{'message': {'content': '{"a":1}'}, 'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 5, 'completion_tokens': 7}},
            {'choices': [{'message': {'content': None, 'refusal': 'no'}, 'finish_reason': 'stop'}]}, {'choices': [{'message': {'content': '{'}, 'finish_reason': 'length'}]},
            {'error': {'message': 'Incorrect API key', 'type': 'invalid_request_error'}}),
        'openai.responses@1': (
            {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"a":1}'}]}], 'usage': {'input_tokens': 5, 'output_tokens': 7}},
            {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'refusal', 'refusal': 'no'}]}]},
            {'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}, 'output': [{'content': [{'type': 'output_text', 'text': '{'}]}]},
            {'error': {'message': 'bad key'}}),
        'gemini.generate@1': (
            {'candidates': [{'content': {'parts': [{'text': '{"a":1}'}]}, 'finishReason': 'STOP'}], 'usageMetadata': {'promptTokenCount': 5, 'candidatesTokenCount': 7}},
            {'promptFeedback': {'blockReason': 'SAFETY'}}, {'candidates': [{'content': {'parts': [{'text': '{'}]}, 'finishReason': 'MAX_TOKENS'}]},
            {'error': {'code': 400, 'message': 'API key not valid'}}),
        'ollama.chat@1': (
            {'message': {'content': '{"a":1}'}, 'done_reason': 'stop', 'prompt_eval_count': 5, 'eval_count': 7}, {'error': 'x'}, {'message': {'content': '{'}, 'done_reason': 'length'},
            {'error': 'model not found'}),
    }
    for family_id, (good, refusal, cut, error) in cases.items():
        f = fam.family(family_id)
        ok = f.parse(200, good)
        assert ok.text == '{"a":1}' and not ok.refused and not ok.truncated and not ok.error and ok.usage == {'input': 5, 'output': 7}, family_id
        assert f.parse(200, cut).truncated, family_id
        assert f.parse(401, error).error, family_id
        if family_id != 'ollama.chat@1':
            assert f.parse(200, refusal).refused, family_id
    assert fam.family('anthropic.messages@1').parse(401, cases['anthropic.messages@1'][3]).error == 'invalid x-api-key'


@pytest.mark.parametrize('payload', [None, [], 'text', {}, {'choices': []}, {'content': 'not a list'}, {'candidates': 'x'}])
def test_a_response_that_is_not_what_the_family_expects_gives_an_empty_reply_not_a_crash(payload):
    for f in fam.FAMILIES.values():
        reply = f.parse(200, payload)
        assert reply.text == '' and not reply.refused


def test_a_provider_error_is_short_and_plain_text():
    long = 'x ' * 1000 + '\n\nsecond line'
    reply = fam.family('openai.chat@1').parse(400, {'error': {'message': long}})
    assert len(reply.error) <= fam.MAX_ERROR_TEXT and '\n' not in reply.error
    assert fam.read_json(b'<html>proxy</html>') is None and fam.read_json(b'\xff\xfe') is None


# -- versions of a family ----------------------------------------------------------------------------------------------------------------------------
def test_a_new_version_of_a_family_sits_beside_the_old_one_and_a_record_never_lands_on_a_guess(monkeypatch):
    changed = fam.Family('openai.chat@2', 'OpenAI chat v2', True, lambda *a, **k: fam.Call('/v2/chat', {}, {'v': 2}), lambda h, k: h, lambda s, p: fam.Reply(text='v2'))
    monkeypatch.setitem(fam.FAMILIES, 'openai.chat@2', changed)
    assert fam.family('openai.chat@1').build('m', 's', 'u', max_tokens=1, options={}).path == '/chat/completions'        # a record pinned to @1 is unchanged
    assert fam.family('openai.chat@2').build('m', 's', 'u', max_tokens=1, options={}).path == '/v2/chat'
    record = validate_provider({'id': 'kimi-v2', 'family': 'openai.chat@2', 'base_url': 'https://api.moonshot.ai/v1'})
    assert record['family'] == 'openai.chat@2'
    with pytest.raises(BIJobError, match='unknown provider family'):
        validate_provider({'id': 'x1', 'family': 'openai.chat@9', 'base_url': 'https://a.example'})
    with pytest.raises(BIJobError, match='known: '):
        validate_provider({'id': 'x1', 'family': 'openai.chat', 'base_url': 'https://a.example'})                      # a version is always named


# -- provider records and the host policy --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('raw,match', [
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'api_key': 'sk-1'}, 'holds no key'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://u:p@x.example'}, 'no credentials'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example/v1?key=1'}, 'no credentials, query'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'ftp://x.example'}, 'http or https'),
    ({'id': 'A', 'family': 'openai.chat@1', 'base_url': 'https://x.example'}, 'provider id'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'headers': {'Authorization': 'Bearer x'}}, 'non-secret'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'headers': {'X-Team': 'a\nb'}}, 'non-secret'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'models': ['bad model!']}, 'model names'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'timeout': 1}, 'timeout'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'max_tokens': 10}, 'max_tokens'),
    ({'id': 'a1', 'family': 'openai.chat@1', 'base_url': 'https://x.example', 'options': {'temperature': 1}}, 'options are'),
])
def test_a_bad_provider_record_is_refused(raw, match):
    with pytest.raises(BIJobError, match=match):
        validate_provider(raw)


def test_a_good_record_takes_the_defaults_and_the_builtin_providers_are_valid_records():
    record = validate_provider({'id': 'gateway', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example/v1/', 'models': ['a', 'b']})
    assert record == {'id': 'gateway', 'label': 'gateway', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example/v1', 'models': ['a', 'b'], 'default_model': 'a',
                      'headers': {}, 'timeout': 60, 'max_tokens': 4096, 'options': {}}
    assert [b['id'] for b in BUILTIN] == ['anthropic', 'openai', 'openai-responses', 'kimi', 'gemini', 'ollama']
    assert builtin('anthropic')['default_model'] == 'claude-opus-5-5' and builtin('anthropic')['options'] == {'refusal_fallback': True} and builtin('nope') is None


def test_the_host_policy_is_off_by_default_allows_only_the_builtin_hosts_then_the_listed_ones_and_private_only_when_listed_so():
    record = builtin('anthropic')
    assert HostPolicy(False).check(record)[0] is False and 'CDEADMIN_BI_AI_ENABLED' in HostPolicy(False).check(record)[1]
    on = HostPolicy(True)
    assert on.check(record) == (True, None, False) and on.check(builtin('kimi'))[0] and on.check(builtin('gemini'))[0]
    custom = validate_provider({'id': 'gw', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example/v1'})
    assert on.check(custom)[0] is False and 'CDEADMIN_BI_AI_HOSTS' in on.check(custom)[1]
    listed = HostPolicy(True, {'llm.corp.example': {}})
    assert listed.check(custom) == (True, None, False)
    wrong_port = validate_provider({'id': 'gw2', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example:8443/v1'})
    assert listed.check(wrong_port)[0] is False
    assert on.check(builtin('ollama'))[0] is False                                    # a local model needs the administrator's say-so
    local = HostPolicy(True, {'localhost': {'scheme': 'http', 'port': 11434, 'allow_private': True}})
    assert local.check(builtin('ollama')) == (True, None, True)
    assert HostPolicy(True, {'localhost': {'scheme': 'http'}}).hosts == {}              # plain http is only ever for an address marked private
    plain = validate_provider({'id': 'p1', 'family': 'openai.chat@1', 'base_url': 'http://api.openai.com/v1'})
    assert on.check(plain)[0] is False                                               # a built-in host is only reached over https


# -- the transport ----------------------------------------------------------------------------------------------------------------------------------------
class Conn:
    def __init__(self, status=200, body=b'{}'):
        self.status, self.body, self.closed, self.sent = status, body, False, None

    def request(self, method, path, body=None, headers=None):
        self.sent = (method, path, body, headers)

    def getresponse(self):
        outer = self

        class R:
            status = outer.status

            def read(self, n=-1):
                return outer.body[:n] if n >= 0 else outer.body
        return R()

    def close(self):
        self.closed = True


def transport(resolved, conn):
    return AiTransport(resolver=lambda host, port, type=None: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (a, port)) for a in resolved], connect=lambda *args: conn)


def call(t, **kw):
    return t.post(scheme='https', host='api.example', port=443, path='/x', headers={}, body=b'{}', timeout=5, **kw)


def test_the_transport_refuses_a_private_address_unless_the_administrator_listed_the_host_as_private():
    ok = Conn(200, b'{"a":1}')
    assert call(transport(['93.184.216.34'], ok)) == (200, b'{"a":1}') and ok.closed
    for bad in ('127.0.0.1', '10.0.0.5', '169.254.169.254', '::1', '192.168.1.9'):
        with pytest.raises(AiTransportError) as refused:
            call(transport([bad], Conn()))
        assert refused.value.code == 'address_refused'
    with pytest.raises(AiTransportError) as mixed:
        call(transport(['93.184.216.34', '10.0.0.5'], Conn()))                         # every answer must be public
    assert mixed.value.code == 'address_refused'
    assert call(transport(['127.0.0.1'], Conn()), allow_private=True)[0] == 200


def test_the_transport_never_follows_a_redirect_limits_the_answer_and_hides_what_went_wrong():
    with pytest.raises(AiTransportError) as redirect:
        call(transport(['93.184.216.34'], Conn(302)))
    assert redirect.value.code == 'redirect_refused'
    with pytest.raises(AiTransportError) as big:
        call(transport(['93.184.216.34'], Conn(200, b'x' * (600 * 1024))))
    assert big.value.code == 'response_too_large'

    class Broken(Conn):
        def request(self, *a, **k):
            raise OSError('secret internal detail 10.0.0.7')
    with pytest.raises(AiTransportError) as failed:
        call(transport(['93.184.216.34'], Broken()))
    assert failed.value.code == 'transport_failed' and '10.0.0.7' not in str(failed.value)

    def no_dns(*a, **k):
        raise OSError('nope')
    with pytest.raises(AiTransportError) as dns:
        call(AiTransport(resolver=no_dns))
    assert dns.value.code == 'dns_failed'


def test_a_key_is_scrubbed_from_any_message_and_a_models_answer_is_read_as_data():
    assert scrub('Incorrect API key provided: sk-secret-123.', 'sk-secret-123') == 'Incorrect API key provided: ***.' and scrub('x' * 500, '')[:300] == 'x' * 300
    assert extract_object('```json\n{"a": 1}\n```') == {'a': 1} and extract_object('Sure! {"a": {"b": 2}} done') == {'a': {'b': 2}}
    for bad in ('', 'no json', '[1,2]', '{"a": ', '{} {', 'null'):
        assert extract_object(bad) in (None, {})
