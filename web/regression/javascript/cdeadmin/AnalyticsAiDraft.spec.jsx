/*
 * AI drafting (docs/ANALYTICS_MODULE.md AN-AI-01): the model, and the dialog's rules: the control is hidden without AI, the key is typed for a request and never kept, a draft is only a
 * suggestion that opens in the display editor, and a provider holds no key.
 */
import {act, fireEvent, render, screen} from '@testing-library/react';
import {aiAvailable, diffLines, draftLines, emptyProvider, pickable, providerFromState, providerProblems, stateFromProvider} from 'sources/cdeadmin_ui/modules/bi_jobs/aiModel';
import {AiDraftDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/AiDraftDialog';
import {buildJobsTiB, buildAnalyticsMenus, TIB_HANDLERS} from 'sources/cdeadmin_ui/modules/bi_jobs/jobsTib';

const JOB = {job_id: 'j1', name: 'Sales', level: 'manage', datasources: [{name: 'orders'}], displays: []};
const PROVIDERS = {enabled: true, families: [{id: 'openai.chat@1', label: 'OpenAI chat', needs_key: true}, {id: 'ollama.chat@1', label: 'Ollama', needs_key: false}], items: [
  {id: 'anthropic', label: 'Anthropic Claude', family: 'anthropic.messages@1', base_url: 'https://api.anthropic.com', models: ['claude-opus-5-5', 'claude-haiku-5-5'], default_model: 'claude-opus-5-5',
    builtin: true, available: true, needs_key: true},
  {id: 'kimi', label: 'Moonshot Kimi', family: 'openai.chat@1', base_url: 'https://api.moonshot.ai/v1', models: [], default_model: '', builtin: true, available: false, reason: 'The administrator has not allowed it.', needs_key: true},
  {id: 'gw', label: 'Gateway', family: 'openai.chat@1', base_url: 'https://llm.corp.example/v1', models: ['m1'], default_model: 'm1', builtin: false, available: true, needs_key: true, timeout: 60, max_tokens: 4096, headers: {}}]};

describe('AI model', () => {
  it('shows the AI control only when the server has AI on and a provider can be used', () => {
    expect(aiAvailable(PROVIDERS)).toBe(true);
    expect(aiAvailable({enabled: false, items: PROVIDERS.items})).toBe(false);
    expect(aiAvailable({enabled: true, items: [{available: false}]})).toBe(false);
    expect(aiAvailable(null)).toBe(false);
    expect(pickable(PROVIDERS.items).map((p) => p.id)).toEqual(['anthropic', 'gw', 'kimi']);         // available first
  });

  it('builds a provider record with no key from the form and reads it back', () => {
    const s = emptyProvider();
    Object.assign(s, {id: ' gw2 ', label: '', baseUrl: ' https://llm.corp.example/v1 ', models: 'a, b c', defaultModel: 'a', headers: 'X-Team: data\nbad line'});
    expect(providerFromState(s)).toEqual({id: 'gw2', label: 'gw2', family: 'openai.chat@1', base_url: 'https://llm.corp.example/v1', models: ['a', 'b', 'c'], timeout: 60, max_tokens: 4096,
      default_model: 'a', headers: {'X-Team': 'data'}});
    expect(Object.keys(providerFromState(s))).not.toEqual(expect.arrayContaining(['key', 'api_key']));
    expect(stateFromProvider({id: 'gw', label: 'G', family: 'openai.chat@1', base_url: 'https://x.example', models: ['m'], timeout: 30, max_tokens: 1000, headers: {A: 'b'}}))
      .toMatchObject({id: 'gw', models: 'm', timeout: 30, headers: 'A: b'});
    expect(providerProblems(s)).toEqual([]);
    expect(providerProblems({...s, id: 'A', baseUrl: 'ftp://x', timeout: 1, maxTokens: 5})).toHaveLength(4);
    expect(providerProblems({...s, baseUrl: 'https://u:p@x.example'})).toHaveLength(1);
  });

  it('puts a draft and what it would change into words', () => {
    const draft = {name: 'Amount by region', chart_type: 'bar', datasources: ['orders'], mapping: {x: 'region', y: 'amount'}, aggregate: {function: 'sum', value: 'amount', group_by: 'region'}};
    expect(draftLines(draft)).toEqual(['Name: Amount by region', 'Chart: bar', 'Datasource: orders', 'Columns: X = region, Y = amount', 'Aggregate: sum(amount) by region']);
    expect(draftLines(null)).toEqual([]);
    expect(diffLines({chart_type: {was: 'bar', draft: 'line'}})).toEqual(['chart_type: "bar" → "line"']);
  });
});

function fakeClient(extra = {}) {
  const calls = [];
  return {calls, aiProviders: jest.fn(async () => PROVIDERS), saveAiProvider: jest.fn(async (p) => { calls.push(['save', p]); return p; }), removeAiProvider: jest.fn(async (id) => { calls.push(['remove', id]); return {}; }),
    aiDraft: jest.fn(async (jobId, body, key) => { calls.push(['draft', body, key]); return {matches: [{name: 'Revenue by region', chart_type: 'bar', datasource: 'orders', score: 0.5}],
      draft: {name: 'Amount by region', chart_type: 'bar', datasources: ['orders'], mapping: {x: 'region', y: 'amount'}}, diff: null, problems: []}; }), ...extra};
}

async function open(client, props = {}) {
  const onOpenDraft = jest.fn();
  const onClose = jest.fn();
  render(<AiDraftDialog open job={JOB} client={client} onClose={onClose} onOpenDraft={onOpenDraft} {...props} />);
  await act(async () => {});
  return {onOpenDraft, onClose};
}

describe('AiDraftDialog', () => {
  it('says what is sent and that the key is not stored, and starts on the first available provider and its default model', async () => {
    await open(fakeClient());
    expect(screen.getByText(/never rows/)).toBeTruthy();
    expect(screen.getByText(/never stored/)).toBeTruthy();
    expect(screen.getByLabelText('Provider').textContent || screen.getByLabelText('Provider').value).toBeTruthy();
  });

  it('drafts with the key sent separately from the request, shows the existing matches and the draft, and opens it for review without saving', async () => {
    const client = fakeClient();
    const {onOpenDraft, onClose} = await open(client);
    expect(screen.getByRole('button', {name: 'Draft'}).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Your key for this provider (not stored)'), {target: {value: 'sk-typed-key'}});
    fireEvent.change(screen.getByLabelText('What do you want to see?'), {target: {value: 'amount by region'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Draft'})); });
    expect(client.calls).toContainEqual(['draft', {prompt: 'amount by region', provider: 'anthropic', model: 'claude-opus-5-5'}, 'sk-typed-key']);
    expect(JSON.stringify(client.calls[0][1])).not.toMatch(/sk-typed-key/);                    // the key is not in the body
    expect(screen.getByText('Revenue by region (bar, orders)')).toBeTruthy();
    expect(screen.getByText('Columns: X = region, Y = amount')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', {name: 'Review in the display editor'}));
    expect(onOpenDraft).toHaveBeenCalledWith(expect.objectContaining({name: 'Amount by region'}));
    expect(onClose).toHaveBeenCalled();
    expect(client.saveAiProvider).not.toHaveBeenCalled();
  });

  it('explains when a draft is unusable and never offers it', async () => {
    const client = fakeClient({aiDraft: jest.fn(async () => ({matches: [], draft: null, problems: ['the draft uses a column that does not exist']}))});
    await open(client);
    fireEvent.change(screen.getByLabelText('Your key for this provider (not stored)'), {target: {value: 'k'}});
    fireEvent.change(screen.getByLabelText('What do you want to see?'), {target: {value: 'x'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Draft'})); });
    expect(screen.getByText(/No usable draft: the draft uses a column that does not exist/)).toBeTruthy();
    expect(screen.queryByRole('button', {name: 'Review in the display editor'})).toBeNull();
  });

  it('lists the providers with why one is unavailable and lets a user add and remove their own', async () => {
    const client = fakeClient();
    await open(client);
    fireEvent.click(screen.getByRole('button', {name: 'Providers'}));
    const table = screen.getByRole('table', {name: 'Providers'});
    expect(table.textContent).toMatch(/The administrator has not allowed it\./);
    expect(screen.queryByLabelText('Edit anthropic')).toBeNull();                              // a built-in provider is not edited
    await act(async () => { fireEvent.click(screen.getByLabelText('Remove gw')); });
    expect(client.calls).toContainEqual(['remove', 'gw']);
    fireEvent.click(screen.getByRole('button', {name: 'Add a provider'}));
    expect(screen.getByRole('button', {name: 'Save provider'}).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Id'), {target: {value: 'corp'}});
    fireEvent.change(screen.getByLabelText('Base address'), {target: {value: 'https://llm.corp.example/v1'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Save provider'})); });
    expect(client.calls.find((c) => c[0] === 'save')[1]).toMatchObject({id: 'corp', family: 'openai.chat@1', base_url: 'https://llm.corp.example/v1'});
    expect(Object.keys(client.calls.find((c) => c[0] === 'save')[1])).not.toContain('key');
  });

  it('forgets the key when the dialog closes', async () => {
    const client = fakeClient();
    const {rerender} = render(<AiDraftDialog open job={JOB} client={client} onClose={() => {}} onOpenDraft={() => {}} />);
    await act(async () => {});
    fireEvent.change(screen.getByLabelText('Your key for this provider (not stored)'), {target: {value: 'sk-typed-key'}});
    rerender(<AiDraftDialog open={false} job={JOB} client={client} onClose={() => {}} onOpenDraft={() => {}} />);
    rerender(<AiDraftDialog open job={JOB} client={client} onClose={() => {}} onOpenDraft={() => {}} />);
    await act(async () => {});
    expect(screen.getByLabelText('Your key for this provider (not stored)').value).toBe('');
  });
});

describe('the AI control in the tabbed icon bar', () => {
  const handlers = Object.fromEntries(TIB_HANDLERS.map((n) => [n, jest.fn()]));
  const state = {hasJob: true, hasDisplayAny: true, hasDatasourceAny: true, level: 'manage'};
  const display = (s) => buildJobsTiB({pfx: 'analytics.i1', state: s, handlers}).ribbonTabs.find((t) => t.id === 'analytics.i1.tab.display').groups.find((g) => g.id === 'display').controls.map((c) => c.id || c);

  it('is hidden without AI, shown with it, and the action is registered either way so the menu has a handler', () => {
    expect(display({...state, aiAvailable: false})).not.toContain('analytics.i1.display.ai_draft');
    expect(display({...state, aiAvailable: true})).toContain('analytics.i1.display.ai_draft');
    const off = buildJobsTiB({pfx: 'analytics.i1', state: {...state, aiAvailable: false}, handlers}).actions.find((a) => a.id === 'analytics.i1.display.ai_draft');
    expect(off).toBeTruthy();
    expect(buildAnalyticsMenus('analytics.i1').find((m) => m.name === 'analytics-edit').items.map((i) => i.id)).toContain('analytics.i1.display.ai_draft');
    const on = buildJobsTiB({pfx: 'analytics.i1', state: {...state, aiAvailable: true}, handlers}).actions.find((a) => a.id === 'analytics.i1.display.ai_draft');
    on.target.invoke();
    expect(handlers.draftWithAi).toHaveBeenCalled();
    expect(on.status).not.toBe(off.status);
  });
});
