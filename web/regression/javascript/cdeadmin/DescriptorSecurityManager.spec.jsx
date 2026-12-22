import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import Theme from 'sources/Theme';
import DescriptorSecurityManager, {principalLabel} from '../../../pgadmin/static/js/cdeadmin_ui/security/DescriptorSecurityManager';
import {scopedEndpointUrl} from '../../../pgadmin/static/js/cdeadmin_ui/security/providerList';
import SecurityManagerSurface from '../../../pgadmin/static/js/cdeadmin_ui/security/SecurityManagerSurface';
import {resetDescriptorClient} from '../../../pgadmin/static/js/cdeadmin_ui/objects';
import {loadEngineBundle} from '../families/familyFixtures';

const mockEditor = jest.fn();
jest.mock('../../../pgadmin/static/js/cdeadmin_ui/objects/ProviderObjectEditorHost', () => ({
  __esModule: true,
  ...jest.requireActual('../../../pgadmin/static/js/cdeadmin_ui/objects/ProviderObjectEditorHost'),
  default: (props) => { mockEditor(props); return <div data-testid="editor">{`${props.mode}:${props.resourceKind}:${props.resourceId || ''}`}</div>; },
}));
const mockLegacy = jest.fn();
jest.mock('../../../pgadmin/static/js/cdeadmin_ui/security/PrincipalSecurityManager', () => ({
  __esModule: true,
  default: (props) => { mockLegacy(props); return <div data-testid="legacy-manager" />; },
}));

const user = (name, extra = {}) => ({resource_kind: 'user', resource_id: `user:${name}`, display_name: name, native: {...extra}});
const role = (name, extra = {}) => ({resource_kind: 'role', resource_id: `role:${name}`, display_name: name, native: {...extra}});

function makeApi(engine, items, {failList = false} = {}) {
  const posts = [];
  const api = {
    get: jest.fn(async () => ({data: {success: 1, data: loadEngineBundle(engine)}})),
    post: jest.fn(async (_url, payload) => {
      posts.push(payload);
      if(payload.action === 'resource_page') {
        if(failList) throw new Error('The account may not list principals');
        return {data: {success: 1, data: {items, next_cursor: null, generation: 'g'}}};
      }
      if(payload.action === 'visual_admin_validate') return {data: {success: 1, data: {valid: true, errors: []}}};
      if(payload.action === 'visual_admin_plan') {
        return {data: {success: 1, data: {plan_id: 'p', plan_digest: 'd', state: 'ready', execution_available: true,
          command_preview: {statements: [{source: 'GRANT "R1" TO USER "X"'}]}}}};
      }
      return {data: {success: 1, data: {}}};
    }),
  };
  return {api, posts};
}

const mount = (props) => render(<Theme><DescriptorSecurityManager endpointUrl="/ws/1" {...props} /></Theme>);

describe('DescriptorSecurityManager', () => {
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); mockLegacy.mockClear(); });

  it('lists only the principals the descriptor declares for the server scope', async () => {
    // The endpoint returns both kinds; Firebird users are server-wide and roles are per database.
    const {api} = makeApi('firebird', [user('ALICE'), user('BOB'), role('AUDITOR')]);
    mount({api, engine: 'firebird', scope: 'server'});
    expect(await screen.findByRole('button', {name: 'ALICE'})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'BOB'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'AUDITOR'})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'New user'})).toBeInTheDocument();
    // A single principal kind needs no kind switcher.
    expect(screen.queryByRole('group', {name: 'Principal kind'})).not.toBeInTheDocument();
  });

  it('lists roles, not users, at database scope and names them from the descriptor', async () => {
    const {api, posts} = makeApi('firebird', [user('ALICE'), role('AUDITOR')]);
    mount({api, engine: 'firebird', scope: 'database', databaseTargetId: 'db-1'});
    expect(await screen.findByRole('button', {name: 'AUDITOR'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'ALICE'})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'New role'})).toBeInTheDocument();
    // The list request is scoped to the database, as the provider requires.
    expect(posts.find((p) => p.action === 'resource_page').request.database_target_id).toBe('db-1');
  });

  it('filters the roster', async () => {
    const {api} = makeApi('firebird', [user('ALICE'), user('BOB')]);
    mount({api, engine: 'firebird', scope: 'server'});
    await screen.findByRole('button', {name: 'ALICE'});
    fireEvent.change(screen.getByLabelText('Filter'), {target: {value: 'bo'}});
    expect(screen.queryByRole('button', {name: 'ALICE'})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'BOB'})).toBeInTheDocument();
  });

  it('opens a selected principal in the role-family editor, and a new one in create mode with its variant', async () => {
    const {api} = makeApi('firebird', [role('AUDITOR')]);
    mount({api, engine: 'firebird', scope: 'database', databaseTargetId: 'db-1'});
    fireEvent.click(await screen.findByRole('button', {name: 'AUDITOR'}));
    expect((await screen.findByTestId('editor')).textContent).toBe('alter:role:role:AUDITOR');
    fireEvent.click(screen.getByRole('button', {name: 'New role'}));
    await waitFor(() => expect(screen.getByTestId('editor').textContent).toBe('create:role:'));
    expect(mockEditor.mock.calls.at(-1)[0].initialRecord).toEqual({variant: 'role'});
  });

  it('offers the engine\'s declared membership operations and runs one against the selected role', async () => {
    const {api, posts} = makeApi('firebird', [role('AUDITOR')]);
    mount({api, engine: 'firebird', scope: 'database', databaseTargetId: 'db-1'});
    fireEvent.click(await screen.findByRole('button', {name: 'AUDITOR'}));
    expect(await screen.findByRole('button', {name: 'Revoke role membership'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Grant role membership'}));
    fireEvent.change(await screen.findByRole('textbox', {name: /Member/}), {target: {value: 'X'}});
    fireEvent.click(await screen.findByRole('button', {name: 'Preview'}));
    await waitFor(() => expect(posts.some((p) => p.action === 'visual_admin_plan')).toBe(true));
    const planned = posts.find((p) => p.action === 'visual_admin_plan').request;
    expect(planned).toMatchObject({resource_kind: 'role', operation_id: 'grant', database_target_id: 'db-1'});
    expect(planned.target_resource.display_name).toBe('AUDITOR');
    expect(planned.draft).toMatchObject({member: 'X', member_kind: 'USER'});
  });

  it('shows the memberships the descriptor says the resource carries', async () => {
    const memberships = [{grantee: 'ALICE', default_role: true, grant_option: 2, grantor: 'SYSDBA'},
      {grantee: 'BOB', default_role: false, grant_option: 0, grantor: 'SYSDBA'}];
    const {api} = makeApi('firebird', [role('AUDITOR', {memberships})]);
    mount({api, engine: 'firebird', scope: 'database', databaseTargetId: 'db-1'});
    fireEvent.click(await screen.findByRole('button', {name: 'AUDITOR'}));
    const table = await screen.findByRole('region', {name: 'Memberships'});
    const rows = Array.from(table.querySelectorAll('tbody tr')).map((tr) =>
      Array.from(tr.querySelectorAll('td')).map((td) => td.textContent));
    expect(rows).toEqual([['ALICE', 'Yes', 'Yes', 'SYSDBA'], ['BOB', 'No', 'No', 'SYSDBA']]);
  });

  it('explains an engine with no principals instead of offering an empty manager', async () => {
    const {api} = makeApi('sqlite', []);
    mount({api, engine: 'sqlite', scope: 'server'});
    expect(await screen.findByText(/no users, roles or GRANT\/REVOKE/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: /^New /})).not.toBeInTheDocument();
  });

  it('reports a provider failure instead of an empty list', async () => {
    const {api} = makeApi('firebird', [], {failList: true});
    mount({api, engine: 'firebird', scope: 'server'});
    expect(await screen.findByRole('alert')).toHaveTextContent('may not list principals');
  });

  it('labels a principal by the descriptor identity fields', () => {
    const mysql = loadEngineBundle('mysql').security.principals[0];
    expect(principalLabel(mysql, user('app', {name: 'app', host: '10.0.%'}))).toBe('app@10.0.%');
    const firebird = loadEngineBundle('firebird').security.principals[0];
    expect(principalLabel(firebird, user('ALICE', {name: 'ALICE'}))).toBe('ALICE');
  });
});

describe('SecurityManagerSurface', () => {
  const legacyProps = {engine: 'postgresql', sid: 3, scope: 'server', instanceId: 'x'};
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); mockLegacy.mockClear(); });

  it('serves an engine whose security descriptor is complete with the descriptor-driven manager', async () => {
    const {api} = makeApi('firebird', [user('ALICE')]);
    render(<Theme><SecurityManagerSurface api={api} endpointUrl="/ws/1" engine="firebird" scope="server" sid={3} /></Theme>);
    expect(await screen.findByRole('button', {name: 'ALICE'})).toBeInTheDocument();
    expect(screen.queryByTestId('legacy-manager')).not.toBeInTheDocument();
  });

  it('keeps an engine without a complete security descriptor on the previous manager', async () => {
    const {api} = makeApi('sqlite', []);
    render(<Theme><SecurityManagerSurface api={api} endpointUrl="/ws/1" {...legacyProps} engine="sqlite" /></Theme>);
    expect(await screen.findByTestId('legacy-manager')).toBeInTheDocument();
    expect(mockLegacy.mock.calls[0][0]).toMatchObject({sid: 3, engine: 'sqlite'});
  });

  it('falls back to the previous manager when no endpoint is known', () => {
    render(<Theme><SecurityManagerSurface {...legacyProps} /></Theme>);
    expect(screen.getByTestId('legacy-manager')).toBeInTheDocument();
  });

  it('falls back when the descriptor bundle cannot be loaded', async () => {
    const api = {get: jest.fn(async () => { throw new Error('offline'); }), post: jest.fn()};
    render(<Theme><SecurityManagerSurface api={api} endpointUrl="/ws/1" {...legacyProps} /></Theme>);
    expect(await screen.findByTestId('legacy-manager')).toBeInTheDocument();
  });
});

describe('DescriptorSecurityManager with one account catalog (MySQL)', () => {
  const account = (name, extra = {}) => user(name, {name, host: '%', ...extra});
  const asRole = (name) => ({resource_kind: 'role', resource_id: `role:${name}@%`, display_name: `${name}@%`, native: {name, host: '%'}});
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); });

  it('shows one Accounts roster, marks what the server reports, and offers both creations', async () => {
    const items = [account('app', {account_locked: 'N', role_usage_observed: false}),
      account('reader', {account_locked: 'Y', role_usage_observed: true}), asRole('reader')];
    const {api} = makeApi('mysql', items.map((item) => (item.resource_kind === 'user'
      ? {...item, display_name: `${item.display_name}@%`} : item)));
    mount({api, engine: 'mysql', scope: 'server'});
    expect(await screen.findByRole('button', {name: /^reader@%/})).toHaveTextContent('Locked, Used as a role');
    expect(screen.getByRole('button', {name: /^app@%/})).not.toHaveTextContent('Locked');
    // The role listing is not a second roster.
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(screen.queryByRole('group', {name: 'Principal kind'})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'New account'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'New role'}));
    await waitFor(() => expect(screen.getByTestId('editor').textContent).toBe('create:role:'));
    expect(mockEditor.mock.calls.at(-1)[0].initialRecord).toEqual({variant: 'role'});
  });

  it('runs a role operation against the role resource of the selected account', async () => {
    const {api, posts} = makeApi('mysql', [{...account('reader'), display_name: 'reader@%'}, asRole('reader')]);
    mount({api, engine: 'mysql', scope: 'server'});
    fireEvent.click(await screen.findByRole('button', {name: /^reader@%/}));
    fireEvent.click(await screen.findByRole('button', {name: 'Grant role membership'}));
    fireEvent.change(await screen.findByRole('textbox', {name: /Recipient user/}), {target: {value: 'x'}});
    fireEvent.click(await screen.findByRole('button', {name: 'Preview'}));
    await waitFor(() => expect(posts.some((p) => p.action === 'visual_admin_plan')).toBe(true));
    expect(posts.find((p) => p.action === 'visual_admin_plan').request)
      .toMatchObject({resource_kind: 'role', operation_id: 'grant', target_resource: {resource_id: 'role:reader@%'}});
  });
});


describe('DescriptorSecurityManager membership and held grants (MySQL)', () => {
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); });
  // As the MySQL provider reports an account: user and host, no name.
  const account = {resource_kind: 'user', resource_id: 'user:app@%', display_name: 'app@%', native: {
    user: 'app', host: '%',
    member_of: [{role: 'reader@%', user: 'reader', host: '%', admin_option: true, default_role: true}]}};
  const roleRow = {resource_kind: 'role', resource_id: 'role:app@%', display_name: 'app@%', native: {
    name: 'app', host: '%', members: [{principal: 'x@%', user: 'x', host: '%', admin_option: false}]}};
  const grant = {resource_kind: 'privilege', resource_id: 'g1', display_name: 'g', native: {
    grantee: '\'app\'@\'%\'', scope: 'global', privilege: 'PROCESS', is_grantable: 'NO'}};
  const cells = (table) => Array.from(table.querySelectorAll('tbody tr')).map((tr) =>
    Array.from(tr.querySelectorAll('td')).map((td) => td.textContent));

  it('shows the roles an account holds, the members of its role, and every grant it holds', async () => {
    const {api} = makeApi('mysql', [account, roleRow, grant]);
    mount({api, engine: 'mysql', scope: 'server'});
    fireEvent.click(await screen.findByRole('button', {name: /^app@%/}));
    expect(cells(await screen.findByRole('region', {name: 'Roles held'}))).toEqual([['reader@%', 'Yes', 'Yes']]);
    expect(cells(screen.getByRole('region', {name: 'Members'}))).toEqual([['x@%', 'No']]);
    expect(cells(screen.getByRole('region', {name: 'Privileges held'}))).toEqual([['global', '', 'PROCESS', '', 'No']]);
  });
});

describe('DescriptorSecurityManager access notices (MySQL)', () => {
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); });
  const server = (failures) => ({resource_kind: 'server', resource_id: 'server:MySQL', display_name: 'MySQL',
    native: {catalog_coverage: {state: 'partial', failures}}});
  const denied = {catalog_object: 'mysql.user', category: 'permission_denied', error_code: '1142'};

  it('says so when the connected account could not read the account catalog, instead of showing an unexplained empty roster', async () => {
    const {api} = makeApi('mysql', [server([denied])]);
    mount({api, engine: 'mysql', scope: 'server'});
    expect(await screen.findByText(/not allowed to read the MySQL account catalog/)).toBeInTheDocument();
    expect(screen.getByText(/No accounts found/)).toBeInTheDocument();
  });

  it('shows nothing when the failures are about something else, or there are none', async () => {
    const other = {catalog_object: 'mysql.servers', category: 'permission_denied'};
    const {api} = makeApi('mysql', [server([other, {catalog_object: 'mysql.user', category: 'query_failed'}]),
      {resource_kind: 'user', resource_id: 'user:a@%', display_name: 'a@%', native: {user: 'a', host: '%'}}]);
    mount({api, engine: 'mysql', scope: 'server'});
    await screen.findByRole('button', {name: /^a@%/});
    expect(screen.queryByText(/not allowed to read/)).not.toBeInTheDocument();
  });

  it('applies only to engines that declare a notice', async () => {
    const {api} = makeApi('firebird', [server([denied]), {resource_kind: 'user', resource_id: 'user:A', display_name: 'A', native: {}}]);
    mount({api, engine: 'firebird', scope: 'server'});
    await screen.findByRole('button', {name: 'A'});
    expect(screen.queryByText(/not allowed to read/)).not.toBeInTheDocument();
  });
});


describe('DescriptorSecurityManager held grants inside databases (PostgreSQL)', () => {
  beforeEach(() => { resetDescriptorClient(); mockEditor.mockClear(); });
  const acl = (grantee, privilege) => ({grantee, grantee_kind: 'role', grantor: 'owner', privilege, grant_option: false});
  const database = (name, oid, extra = {}) => ({resource_kind: 'database', resource_id: `db:${oid}`, display_name: name,
    display_path: [name], native: {catalog_metadata: {did: oid, datallowconn: true, ...extra}}});
  const reader = {resource_kind: 'role', resource_id: 'role:reader', display_name: 'reader', native: {name: 'reader', rolname: 'reader'}};
  const SERVER = [reader, database('sales', 16384), database('ops', 16385), database('template0', 4, {datallowconn: false})];
  const SALES = [{resource_kind: 'table', resource_id: 't:1', display_name: 'orders', display_path: ['sales', 'public', 'orders'],
    native: {privileges: [acl('reader', 'SELECT')], privileges_default: false}}];

  function apiFor() {
    const posts = [];
    return {posts, api: {
      get: jest.fn(async () => ({data: {success: 1, data: loadEngineBundle('postgresql')}})),
      post: jest.fn(async (url, payload) => {
        posts.push(payload);
        const target = payload.request?.database_target_id;
        // The server needs the URL to name the same database as the request body.
        if(target) expect(url).toBe(`/ws/1?database_target_id=${encodeURIComponent(target)}`);
        if(!target) return {data: {success: 1, data: {items: SERVER, next_cursor: null, generation: 'g'}}};
        if(target === 'postgresql-database:16384') return {data: {success: 1, data: {items: SALES, next_cursor: null, generation: 'g'}}};
        throw Object.assign(new Error('This database is not connected.'), {response: {status: 409, data: {errormsg: 'This database is not connected.'}}});
      }),
    }};
  }

  it('lists what the role holds in each connected database and names the databases it could not read', async () => {
    const {api, posts} = apiFor();
    render(<Theme><DescriptorSecurityManager endpointUrl="/ws/1" api={api} engine="postgresql" scope="server" /></Theme>);
    fireEvent.click(await screen.findByRole('button', {name: /^reader/}));
    const held = await screen.findByRole('region', {name: 'Privileges held'});
    await waitFor(() => expect(held.textContent).toMatch(/sales/));
    expect(held.textContent).toMatch(/public\.orders/);
    expect(held.textContent).toMatch(/SELECT/);
    expect(held.textContent).toMatch(/could not be read.*: ops\./);
    expect(held.textContent).not.toMatch(/template0/);
    const asked = posts.filter((p) => p.action === 'resource_page').map((p) => p.request?.database_target_id).filter(Boolean);
    expect(asked.sort()).toEqual(['postgresql-database:16384', 'postgresql-database:16385']);
  });
});


describe('scopedEndpointUrl', () => {
  it('replaces the server-scope target, keeps other query parts, and adds one when there is none', () => {
    expect(scopedEndpointUrl('/ws/1?database_target_id=cdeadmin-server-scope', 'postgresql-database:5'))
      .toBe('/ws/1?database_target_id=postgresql-database%3A5');
    expect(scopedEndpointUrl('/ws/1?a=b&database_target_id=x&c=d', 't')).toBe('/ws/1?a=b&c=d&database_target_id=t');
    expect(scopedEndpointUrl('/ws/1', 't')).toBe('/ws/1?database_target_id=t');
  });
});
