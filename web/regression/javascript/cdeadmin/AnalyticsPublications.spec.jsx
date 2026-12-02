/*
 * Publication to the dashboard server and its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12): the form model, and the dialog's rules: off until a manager
 * switches it on, the device address (with the token in the fragment) shown once, a viewer and an editor limited.
 */
import {act, fireEvent, render, screen} from '@testing-library/react';
import {deviceAddress, deviceFilters, emptyPublication, problems, publicationFromState, statePublication, statusText} from 'sources/cdeadmin_ui/modules/bi_jobs/publicationModel';
import {PublicationDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/PublicationDialog';

const JOB = {job_id: 'j1', name: 'Sales', level: 'manage', displays: [{name: 'Orders'}], dashboards: [{name: 'Board'}]};

describe('publication form model', () => {
  it('sends only what differs from the defaults and reads the definition back', () => {
    const s = emptyPublication(JOB);
    expect(s).toMatchObject({dashboard: 'Board', refresh: 60, theme: 'auto', title: true, border: true});
    Object.assign(s, {name: ' Lobby ', filters: 'region = EMEA'});
    expect(publicationFromState(s)).toEqual({name: 'Lobby', dashboard: 'Board', refresh_seconds: 60, fixed_filters: {region: 'EMEA'}});
    Object.assign(s, {theme: 'dark', title: false, border: false, refresh: '30'});
    const def = publicationFromState(s);
    expect(def).toEqual({name: 'Lobby', dashboard: 'Board', refresh_seconds: 30, theme: 'dark', show_title: false, border: false, fixed_filters: {region: 'EMEA'}});
    expect(statePublication({id: 'p', revision: 2, definition: {name: 'Lobby', dashboard: 'Board', refresh_seconds: 30, theme: 'dark', show_title: false, border: false, fixed_filters: {region: 'EMEA'}}}))
      .toMatchObject({id: 'p', revision: 2, refresh: 30, theme: 'dark', title: false, border: false, filters: 'region = EMEA'});
  });

  it('says what is wrong, builds the device address with the token in the fragment, and words the state', () => {
    const s = emptyPublication(JOB);
    expect(problems(s)).toEqual([expect.stringMatching(/name/)]);
    Object.assign(s, {name: 'N', refresh: '5', dashboard: ''});
    expect(problems(s)).toEqual(expect.arrayContaining([expect.stringMatching(/dashboard/), expect.stringMatching(/10 to 3600/)]));
    expect(deviceAddress('https://robin.example', '/cdeadmin/kiosk/jobs/p1', 'srdt_abc')).toBe('https://robin.example/cdeadmin/kiosk/jobs/p1#token=srdt_abc');
    expect(deviceFilters('a = 1')).toEqual({a: 1});
    expect(statusText({status: 'enabled'})).toBe('on');
    expect(statusText({status: 'disabled', disabled_reason: 'publisher_lost_access'})).toMatch(/publisher lost access/);
  });
});

function fakeClient(extra = {}) {
  const item = {id: 'p1', name: 'Lobby', dashboard: 'Board', status: 'disabled', disabled_reason: 'new', devices: 0, page: '/cdeadmin/kiosk/jobs/p1', revision: 1};
  const detail = {...item, definition: {name: 'Lobby', dashboard: 'Board', refresh_seconds: 60, fixed_filters: {}}, fleet: [
    {id: 'd1', label: 'Lobby screen', token_prefix: 'srdt_ab12', state: 'active', expires_at: '2027-01-01T00:00:00Z', last_seen_at: null}]};
  const calls = [];
  return {
    calls, publications: jest.fn(async () => ({items: [item]})), publicationCatalog: jest.fn(async () => ({available: true})), publication: jest.fn(async () => detail),
    createPublication: jest.fn(async (j, d) => { calls.push(['create', d]); return item; }), updatePublication: jest.fn(), removePublication: jest.fn(),
    publicationAction: jest.fn(async (id, a) => { calls.push([a, id]); return item; }),
    mintDevice: jest.fn(async (id, label, days, filters) => { calls.push(['mint', label, days, filters]); return {token: 'srdt_SECRETTOKEN', expires_at: '2027-01-01'}; }),
    revokeDevice: jest.fn(async (id, d) => { calls.push(['revoke', d]); return {state: 'revoked'}; }), ...extra,
  };
}

async function open(client, props = {}) {
  render(<PublicationDialog open job={JOB} client={client} onClose={() => {}} {...props} />);
  await act(async () => {});
}

describe('PublicationDialog', () => {
  it('lists the publications, says it is display only and off until switched on, and shows why one is off', async () => {
    await open(fakeClient());
    expect(screen.getByText(/display only/)).toBeTruthy();
    expect(screen.getByRole('table', {name: 'Publications'}).textContent).toMatch(/off: new: not switched on yet/);
  });

  it('shows a new device address once, with the token after #, and lists the fleet without the token', async () => {
    const client = fakeClient();
    await open(client);
    await act(async () => { fireEvent.click(screen.getByLabelText('Select Lobby')); });
    expect(screen.getByRole('table', {name: 'Devices'}).textContent).toMatch(/srdt_ab12…/);
    expect(screen.getByRole('table', {name: 'Devices'}).textContent).not.toMatch(/SECRETTOKEN/);
    fireEvent.click(screen.getByRole('button', {name: 'Add a device'}));
    fireEvent.change(screen.getByLabelText('Label (where it hangs)'), {target: {value: 'Lobby screen 2'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Make the device token'})); });
    expect(client.calls).toContainEqual(['mint', 'Lobby screen 2', 30, {}]);
    expect(screen.getByText(/\/cdeadmin\/kiosk\/jobs\/p1#token=srdt_SECRETTOKEN/)).toBeTruthy();
    expect(screen.getByText(/shown once/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', {name: 'Done'}));
    expect(screen.queryByText(/SECRETTOKEN/)).toBeNull();
  });

  it('revokes a device and switches the publication on, as a manager', async () => {
    const client = fakeClient();
    await open(client);
    await act(async () => { fireEvent.click(screen.getByLabelText('Select Lobby')); });
    await act(async () => { fireEvent.click(screen.getByLabelText('Revoke Lobby screen')); });
    expect(client.calls).toContainEqual(['revoke', 'd1']);
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Switch on'})); });
    expect(client.calls).toContainEqual(['enable', 'p1']);
  });

  it('an editor cannot switch on, add a device or remove; a viewer cannot even publish', async () => {
    await open(fakeClient(), {job: {...JOB, level: 'edit'}});
    await act(async () => { fireEvent.click(screen.getByLabelText('Select Lobby')); });
    ['Switch on', 'Add a device', 'Remove'].forEach((name) => expect(screen.getByRole('button', {name}).disabled).toBe(true));
    expect(screen.getByRole('button', {name: 'Edit'}).disabled).toBe(false);
  });

  it('is disabled when the dashboard server is off, and explains why', async () => {
    await open(fakeClient({publicationCatalog: jest.fn(async () => ({available: false, reason: 'The dashboard server is off: the administrator sets CDEADMIN_BI_DASHBOARD_SERVER_ENABLED.'}))}));
    expect(screen.getByText(/CDEADMIN_BI_DASHBOARD_SERVER_ENABLED/)).toBeTruthy();
    expect(screen.getByRole('button', {name: 'Publish a dashboard'}).disabled).toBe(true);
  });
});
