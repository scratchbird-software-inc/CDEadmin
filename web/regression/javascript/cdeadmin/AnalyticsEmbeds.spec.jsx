/*
 * Embeds of a job (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10; mockup 29): the form model, and the dialog's rules: off until a manager switches it on, the
 * signing secret shown once, no `off` parameter mode.
 */
import {act, fireEvent, render, screen} from '@testing-library/react';
import {PARAMETER_MODES, embedFromState, emptyEmbed, parseOrigins, problems, stateFromEmbed, statusText} from 'sources/cdeadmin_ui/modules/bi_jobs/embedModel';
import {EmbedDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/EmbedDialog';

const JOB = {job_id: 'j1', name: 'Sales', level: 'manage', displays: [{name: 'Orders'}], dashboards: [{name: 'Board'}]};

describe('embed form model', () => {
  it('has three parameter modes and no off, and sends only what differs from the defaults', () => {
    expect(PARAMETER_MODES.map((m) => m.value)).toEqual(['locked', 'editable', 'hidden']);
    const s = emptyEmbed(JOB);
    expect(s).toMatchObject({targetKind: 'dashboard', targetName: 'Board', theme: 'auto', title: true, border: true, download: false, requireJti: false});
    Object.assign(s, {name: ' Public ', origins: 'https://a.example.org, https://b.example.org\nhttps://a.example.org', parameters: [{id: 'region', mode: 'locked'}, {id: ' ', mode: 'hidden'}]});
    expect(embedFromState(s)).toEqual({name: 'Public', target: {kind: 'dashboard', name: 'Board'}, origins: ['https://a.example.org', 'https://b.example.org', 'https://a.example.org'],
      parameters: [{id: 'region', mode: 'locked'}], max_token_lifetime_seconds: 600});
    Object.assign(s, {theme: 'dark', title: false, download: true, requireJti: true});
    expect(embedFromState(s)).toMatchObject({require_jti: true, display: {theme: 'dark', title: false, download: true}});
  });

  it('reads an embed back from the server definition', () => {
    const back = stateFromEmbed({id: 'e', revision: 4, definition: {name: 'N', target: {kind: 'display', name: 'Orders'}, origins: ['https://a.example.org'],
      parameters: [{id: 'region', mode: 'editable'}], max_token_lifetime_seconds: 90, require_jti: true, display: {theme: 'light', title: false, border: true, download: false}}});
    expect(back).toMatchObject({id: 'e', revision: 4, name: 'N', origins: 'https://a.example.org', lifetime: 90, theme: 'light', title: false, requireJti: true});
    expect(parseOrigins('a b,c')).toEqual(['a', 'b', 'c']);
  });

  it('says what is wrong with the form', () => {
    const s = emptyEmbed(JOB);
    expect(problems(s)).toEqual([expect.stringMatching(/name/)]);
    Object.assign(s, {name: 'N', origins: 'https://*.example.org', parameters: [{id: 'a', mode: 'locked'}, {id: 'a', mode: 'hidden'}], lifetime: 5});
    expect(problems(s)).toEqual(expect.arrayContaining([expect.stringMatching(/exact/), expect.stringMatching(/once/), expect.stringMatching(/30 seconds/)]));
    Object.assign(s, {origins: 'https://intranet.example.org:8443', parameters: [], lifetime: 600});
    expect(problems(s)).toEqual([]);
  });

  it('words the state, including why an embed is off', () => {
    expect(statusText({status: 'enabled'})).toBe('on');
    expect(statusText({status: 'revoked'})).toBe('revoked');
    expect(statusText({status: 'disabled', disabled_reason: 'changed'})).toBe('off: changed: review it again');
    expect(statusText({status: 'disabled', disabled_reason: 'owner_lost_access'})).toMatch(/owner lost access/);
  });
});

function fakeClient(extra = {}) {
  const item = {id: 'e1', name: 'Public sales', target: {kind: 'display', name: 'Orders'}, status: 'disabled', disabled_reason: 'new'};
  const calls = [];
  return {
    calls, embeds: jest.fn(async () => ({items: [item]})), embedCatalog: jest.fn(async () => ({available: true, downloads: false})),
    embed: jest.fn(async () => ({...item, revision: 1, definition: {name: 'Public sales', target: item.target, origins: ['https://a.example.org'], parameters: []}})),
    createEmbed: jest.fn(async (j, d) => { calls.push(['create', j, d]); return {...item, new_key: {kid: 'k1abc', secret: 'S3CR3T-VALUE'}}; }),
    updateEmbed: jest.fn(), removeEmbed: jest.fn(),
    embedAction: jest.fn(async (id, action) => { calls.push([action, id]); return action === 'rotate' ? {new_key: {kid: 'k2', secret: 'NEW-SECRET'}} : {...item, status: 'enabled'}; }),
    ...extra,
  };
}

async function open(client, props = {}) {
  render(<EmbedDialog open job={JOB} client={client} onClose={() => {}} {...props} />);
  await act(async () => {});
}

describe('EmbedDialog', () => {
  it('says there are no public links, lists the embeds and shows why one is off', async () => {
    await open(fakeClient());
    expect(screen.getByText(/No public links/)).toBeTruthy();
    expect(screen.getByRole('table', {name: 'Embeds'}).textContent).toMatch(/off: new: not switched on yet/);
  });

  it('shows the signing secret once, after it is made, and not again in the list', async () => {
    const client = fakeClient();
    await open(client);
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'New embed'})); });
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Public sales'}});
    fireEvent.change(screen.getByLabelText('Allowed origins (exact, one per line)'), {target: {value: 'https://a.example.org'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Save embed'})); });
    expect(client.calls[0][0]).toBe('create');
    expect(screen.getByText('S3CR3T-VALUE')).toBeTruthy();
    expect(screen.getByText(/shown once/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', {name: 'Done'}));
    expect(screen.queryByText('S3CR3T-VALUE')).toBeNull();
  });

  it('only a manager can switch an embed on; an editor cannot', async () => {
    const editor = fakeClient();
    await open(editor, {job: {...JOB, level: 'edit'}});
    fireEvent.click(screen.getByLabelText('Select Public sales'));
    expect(screen.getByRole('button', {name: 'Switch on'}).disabled).toBe(true);
    expect(screen.getByRole('button', {name: 'Revoke'}).disabled).toBe(true);
  });

  it('is disabled when embeds are off on the server, and explains why', async () => {
    await open(fakeClient({embedCatalog: jest.fn(async () => ({available: false, reason: 'Embeds are off: the administrator sets CDEADMIN_BI_EMBED_ENABLED.'}))}));
    expect(screen.getByText(/CDEADMIN_BI_EMBED_ENABLED/)).toBeTruthy();
    expect(screen.getByRole('button', {name: 'New embed'}).disabled).toBe(true);
  });

  it('shows a rotated secret once', async () => {
    const client = fakeClient();
    await open(client);
    fireEvent.click(screen.getByLabelText('Select Public sales'));
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Rotate key'})); });
    expect(screen.getByText('NEW-SECRET')).toBeTruthy();
    expect(screen.getByText(/previous key still verifies/)).toBeTruthy();
  });
});
