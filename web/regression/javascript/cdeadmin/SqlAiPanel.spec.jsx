/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import SqlAiPanel from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlAiPanel';
import {
  SqlAssistantClient, assistantState, codeBlocks, contextItem, replyParts,
} from '../../../pgadmin/static/js/cdeadmin_ui/modules/ai/SqlAssistantClient';

const Panel = withTheme(SqlAiPanel);
const READY = {projectKey: 'ai-personal-7', assistantId: 'assistant', agentProfileId: 'agent-personal', scopeId: 'editor',
  ready: true, enabled: true, providers: []};

function fakeClient(over = {}) {
  return {
    status: jest.fn().mockResolvedValue({status: READY, failure: ''}),
    setUp: jest.fn().mockResolvedValue(READY),
    ask: jest.fn().mockResolvedValue({text: 'Use an index.\n```sql\nCREATE INDEX i ON t(a);\n```', requiresHumanReview: true,
      conversationId: 'c1', failure: ''}),
    cancel: jest.fn(),
    ...over,
  };
}

describe('SQL Editor AI helpers', () => {
  it('splits replies into prose and code and keeps a block cut off by the output limit', () => {
    expect(replyParts('Try:\n```sql\nselect 1;\n```\nDone')).toEqual([
      {kind: 'text', text: 'Try:\n'}, {kind: 'code', language: 'sql', text: 'select 1;'}, {kind: 'text', text: '\nDone'}]);
    expect(codeBlocks('```SQL\nselect 2')).toEqual([{language: 'sql', code: 'select 2'}]);
    expect(codeBlocks('no code here')).toEqual([]);
  });

  it('sends only what was chosen, as one item for the stored editor scope, and nothing when empty', () => {
    expect(contextItem({sql: 'select 1', error: '  ', plan: undefined, dialect: 'postgresql'}, 'editor'))
      .toEqual([{scopeId: 'editor', revision: '1', content: {sql: 'select 1', dialect: 'postgresql'}}]);
    expect(contextItem({}, 'editor')).toEqual([]);
  });

  it('maps the host answers to the states the panel shows', () => {
    expect(assistantState(null, 'The current user lacks ai.use.').kind).toBe('not_permitted');
    expect(assistantState(null, 'boom').kind).toBe('error');
    expect(assistantState({enabled: false}).kind).toBe('disabled');
    expect(assistantState({enabled: true, ready: false, providers: [{id: 'a', available: false}]}).kind).toBe('no_provider');
    expect(assistantState({enabled: true, ready: false, providers: [{id: 'a', available: true}]}).kind).toBe('setup');
    expect(assistantState({enabled: true, ready: true}).kind).toBe('ready');
  });

  it('asks the host with the stored project, never a policy or scope of its own', async () => {
    const api = {post: jest.fn().mockResolvedValue({data: {data: {output: {text: 'hi'}, requiresHumanReview: true, conversationId: 'c9'}}})};
    const answer = await new SqlAssistantClient(api).ask({setup: READY, prompt: 'why?', shared: {sql: 'select 1'}});
    const [url, body] = api.post.mock.calls[0];
    expect(url).toBe('/cdeadmin/ai/ask');
    expect(Object.keys(body).sort()).toEqual(['agentProfileId', 'assistantId', 'contextItems', 'conversation', 'mode', 'projectKey',
      'prompt', 'turnId']);
    expect(answer).toMatchObject({text: 'hi', conversationId: 'c9', failure: ''});
  });

  it('reports a refusal from the host as text', async () => {
    const api = {post: jest.fn().mockRejectedValue({response: {data: {errormsg: 'AI context content requires ai.use_sensitive_data permission.'}}})};
    const answer = await new SqlAssistantClient(api).ask({setup: READY, prompt: 'x', shared: {sql: 'y'}});
    expect(answer.failure).toMatch(/ai\.use_sensitive_data/);
  });
});

describe('SQL Editor AI panel', () => {
  const shared = {sql: 'select * from t', selection: '', error: 'relation "t" does not exist', plan: '', dialect: 'postgresql'};

  it('offers insert and replace for a reply, runs nothing, and flags it for review', async () => {
    const client = fakeClient();
    const onInsert = jest.fn(); const onReplace = jest.fn();
    render(<Panel shared={shared} client={client} onInsert={onInsert} onReplace={onReplace} />);
    await screen.findByPlaceholderText(/Ask a question/);
    fireEvent.change(screen.getByPlaceholderText(/Ask a question/), {target: {value: 'speed this up'}});
    await act(async () => { fireEvent.click(screen.getByText('Send')); });
    await screen.findByText('CREATE INDEX i ON t(a);');
    expect(screen.getByText(/Review it before you use it/)).toBeInTheDocument();
    fireEvent.click(screen.getByText('Insert at cursor'));
    fireEvent.click(screen.getByText('Replace query'));
    expect(onInsert).toHaveBeenCalledWith('CREATE INDEX i ON t(a);');
    expect(onReplace).toHaveBeenCalledWith('CREATE INDEX i ON t(a);');
    const sent = client.ask.mock.calls[0][0];
    expect(sent.shared).toEqual({dialect: 'postgresql', sql: 'select * from t', error: 'relation "t" does not exist'});
  });

  it('lets the person untick what is shared', async () => {
    const client = fakeClient();
    render(<Panel shared={shared} client={client} onInsert={jest.fn()} onReplace={jest.fn()} />);
    await screen.findByPlaceholderText(/Ask a question/);
    fireEvent.click(screen.getByLabelText('Last error'));
    fireEvent.change(screen.getByPlaceholderText(/Ask a question/), {target: {value: 'q'}});
    await act(async () => { fireEvent.click(screen.getByText('Send')); });
    await waitFor(() => expect(client.ask).toHaveBeenCalled());
    expect(client.ask.mock.calls[0][0].shared).toEqual({dialect: 'postgresql', sql: 'select * from t'});
  });

  it('shares the selection instead of the whole editor when text is selected', async () => {
    const client = fakeClient();
    render(<Panel shared={{...shared, selection: 'select 1'}} client={client} onInsert={jest.fn()} onReplace={jest.fn()} />);
    await screen.findByText('Selected SQL');
    fireEvent.change(screen.getByPlaceholderText(/Ask a question/), {target: {value: 'q'}});
    await act(async () => { fireEvent.click(screen.getByText('Send')); });
    await waitFor(() => expect(client.ask).toHaveBeenCalled());
    expect(client.ask.mock.calls[0][0].shared.sql).toBe('select 1');
  });

  it.each([
    [{status: {enabled: false}, failure: ''}, /not enabled by your administrator/],
    [{status: null, failure: 'The current user lacks ai.use.'}, /does not have access/],
    [{status: {enabled: true, ready: false, providers: []}, failure: ''}, /No AI provider is available/],
  ])('says why it cannot answer (%#)', async (reply, text) => {
    render(<Panel shared={shared} client={fakeClient({status: jest.fn().mockResolvedValue(reply)})}
      onInsert={jest.fn()} onReplace={jest.fn()} />);
    await screen.findByText(text);
    expect(screen.queryByPlaceholderText(/Ask a question/)).toBeNull();
  });

  it('sets the assistant up from the available providers and then accepts questions', async () => {
    const client = fakeClient({status: jest.fn().mockResolvedValue({status: {enabled: true, ready: false, providers: [
      {id: 'ollama', label: 'Ollama', available: true, private: true, default_model: 'llama3'}]}, failure: ''})});
    render(<Panel shared={shared} client={client} onInsert={jest.fn()} onReplace={jest.fn()} />);
    await screen.findByText('Set up');
    await act(async () => { fireEvent.click(screen.getByText('Set up')); });
    expect(client.setUp).toHaveBeenCalledWith({provider: 'ollama', model: 'llama3', runtimeClass: 'self_hosted', credentialRef: ''});
    await screen.findByPlaceholderText(/Ask a question/);
  });
});
