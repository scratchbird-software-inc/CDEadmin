/*
 * The Project Manager's Work Navigator, the spreadsheet import and the asset history and relationships (docs/PROJECT_MANAGER.md PM-AST-04,
 * PM-AST-06, PM-AST-09, PM-D19). The host decides every rule (tools/tests/test_work_store_assets.py); these tests check what the person sees
 * and which calls the screens make.
 */
jest.mock('sources/cdeadmin_ui/modules/project_manager/AssetStatePanel', () => ({__esModule: true, default: () => <div data-testid="asset-state" />}));
jest.mock('sources/cdeadmin_ui/attachments/AttachmentsPanel', () => ({__esModule: true, default: ({ownerKind, ownerId}) => <div data-testid="attachments">{ownerKind}:{ownerId}</div>}));
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import AssetImport, {formatLabel} from 'sources/cdeadmin_ui/modules/project_manager/AssetImport';
import AssetDetails from 'sources/cdeadmin_ui/modules/project_manager/AssetDetails';
import WorkNavigator from 'sources/cdeadmin_ui/modules/project_manager/WorkNavigator';
import ProjectManagerSurface from 'sources/cdeadmin_ui/modules/project_manager/ProjectManagerSurface';
import {workSelection} from 'sources/cdeadmin_ui/modules/project_manager/workSelection';

const TYPE = {id: 't1', name: 'Server', asset_count: 2, fields: [
  {key: 'owner', label: 'Owner', type: 'person'}, {key: 'expires', label: 'Expires', type: 'date', date_role: 'expiry'}]};

const PLAN = (over = {}) => ({
  type_id: 't1', columns: ['Name', 'Owner', 'Expires'], mapping: {Name: 'name', Owner: 'owner', Expires: 'expires'}, key_column: null,
  date_format: '%Y-%m-%d', date_format_candidates: ['%Y-%m-%d'], needs_date_format_confirmation: false, row_count: 3,
  counts: {add: 1, update: 1, unchanged: 0, duplicate: 0, error: 1}, digest: 'd1',
  rows: [{row: 2, action: 'add', name: 'alpha', changes: {}, error: null}, {row: 3, action: 'update', name: 'beta', changes: {owner: ['ann', 'bo']}, error: null},
    {row: 4, action: 'error', name: 'gamma', changes: {}, error: 'Expires must be a date.'}], ...over,
});

function importClient(over = {}) {
  return {
    importPreview: jest.fn().mockResolvedValue(PLAN()),
    importApply: jest.fn().mockResolvedValue({batch_id: 'b1', added: 1, updated: 1, unchanged: 0, skipped: 1,
      not_imported: [{row: 4, action: 'error', error: 'Expires must be a date.'}]}),
    importBatches: jest.fn().mockResolvedValue([{id: 'b0', imported_at: '2026-12-01T10:00:00Z', added: 3, updated: 0, skipped: 0, undone_at: null},
      {id: 'bx', imported_at: '2026-11-30T10:00:00Z', added: 1, updated: 0, skipped: 0, undone_at: '2026-12-01T09:00:00Z'}]),
    undoImport: jest.fn().mockResolvedValue({}), ...over,
  };
}

const Import = withTheme(AssetImport);
const file = (text = 'Name,Owner,Expires\nalpha,ann,2027-01-01\n') => {
  const f = new File([text], 'servers.csv', {type: 'text/csv'});
  f.text = () => Promise.resolve(text);
  return f;
};
async function chooseFile(csv) {
  const input = screen.getByLabelText('Choose a spreadsheet file');
  fireEvent.change(input, {target: {files: [file(csv)]}});
  await screen.findByRole('table', {name: 'Import preview'});
}

describe('AssetImport with a workbook', () => {
  it('has the host read an XLSX or ODS, offers its sheets and imports the chosen one through the same preview', async () => {
    const book = (sheet, csv) => ({format: 'xlsx', formulas: 2, sheet, csv, sheets: [{name: 'Cover', rows: 1, hidden: false}, {name: 'Servers', rows: 3, hidden: false}]});
    const client = importClient({readWorkbook: jest.fn().mockImplementation(async (workbook, sheet) => (sheet === 'Servers' ? book('Servers', 'Name,Owner\nbeta,bo\n') : book('Cover', 'Title\nx\n')))});
    render(<Import client={client} type={TYPE} />);
    const f = new File(['PK'], 'servers.xlsx');
    f.arrayBuffer = () => Promise.resolve(new Uint8Array([80, 75, 3, 4]).buffer);
    fireEvent.change(screen.getByLabelText('Choose a spreadsheet file'), {target: {files: [f]}});
    await screen.findByRole('table', {name: 'Import preview'});
    expect(client.readWorkbook).toHaveBeenCalledWith(btoa('PK\x03\x04'), null);
    expect(screen.getByText(/2 formula cell\(s\) were read as their last stored value, never calculated/)).toBeInTheDocument();
    expect(client.importPreview).toHaveBeenCalledWith('t1', expect.objectContaining({csv: 'Title\nx\n'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Sheet'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Servers (3 rows)'}));
    await waitFor(() => expect(client.importPreview).toHaveBeenCalledWith('t1', expect.objectContaining({csv: 'Name,Owner\nbeta,bo\n'})));
    expect(client.readWorkbook).toHaveBeenLastCalledWith(btoa('PK\x03\x04'), 'Servers');
  });
});

describe('AssetImport', () => {
  it('previews a chosen file with the host\'s suggested mapping and writes nothing', async () => {
    const client = importClient();
    render(<Import client={client} type={TYPE} />);
    await chooseFile();
    expect(client.importPreview).toHaveBeenCalledWith('t1', {csv: 'Name,Owner,Expires\nalpha,ann,2027-01-01\n', mapping: undefined, keyColumn: '', dateFormat: ''});
    expect(screen.getByText(/3 rows: 1 to add, 1 to update, 0 unchanged, 0 duplicate keys skipped, 1 not imported\. Nothing is written until you import\./)).toBeInTheDocument();
    const preview = screen.getByRole('table', {name: 'Import preview'});
    expect(within(preview).getByText('owner: ann → bo')).toBeInTheDocument();
    expect(within(preview).getByText('Expires must be a date.')).toBeInTheDocument();
    expect(client.importApply).not.toHaveBeenCalled();
  });

  it('previews again when a column is mapped differently or a key column is chosen, and sends both on apply with the digest it saw', async () => {
    const client = importClient();
    render(<Import client={client} type={TYPE} />);
    await chooseFile();
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Maps Owner to'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Not imported'}));
    await waitFor(() => expect(client.importPreview).toHaveBeenCalledTimes(2));
    expect(client.importPreview.mock.calls[1][1].mapping).toEqual({Name: 'name', Owner: null, Expires: 'expires'});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Match existing assets by'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Name'}));
    await waitFor(() => expect(client.importPreview).toHaveBeenCalledTimes(3));
    expect(client.importPreview.mock.calls[2][1].keyColumn).toBe('Name');
    fireEvent.click(screen.getByRole('button', {name: 'Import 2 rows'}));
    await waitFor(() => expect(client.importApply).toHaveBeenCalledWith('t1', expect.objectContaining({keyColumn: 'Name', digest: 'd1', dateFormat: '%Y-%m-%d'})));
    const result = await screen.findByRole('region', {name: 'Import result'});
    expect(result).toHaveTextContent('Imported: 1 added, 1 updated, 0 unchanged, 1 skipped.');
    expect(result).toHaveTextContent('Row 4: Expires must be a date.');
  });

  it('will not import until an ambiguous date format is chosen, and offers the formats in words', async () => {
    const ambiguous = PLAN({date_format: null, date_format_candidates: ['%d/%m/%Y', '%m/%d/%Y'], needs_date_format_confirmation: true});
    const client = importClient({importPreview: jest.fn().mockResolvedValue(ambiguous)});
    render(<Import client={client} type={TYPE} />);
    await chooseFile('Name,Expires\nalpha,01/02/2027\n');
    expect(screen.getByText(/More than one date format fits this file/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Import 2 rows'})).toBeDisabled();
    expect(formatLabel('%d/%m/%Y')).toBe('DD/MM/YYYY');
    expect(formatLabel('%B %d, %Y')).toBe('Month DD, YYYY');
    client.importPreview.mockResolvedValue(PLAN({date_format: '%d/%m/%Y', date_format_candidates: ['%d/%m/%Y', '%m/%d/%Y']}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Dates in the file are written'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'DD/MM/YYYY'}));
    await waitFor(() => expect(client.importPreview.mock.calls[1][1].dateFormat).toBe('%d/%m/%Y'));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Import 2 rows'})).toBeEnabled());
  });

  it('lists earlier imports, undoes one that is still in force and shows the host\'s refusal', async () => {
    const client = importClient();
    client.undoImport.mockRejectedValueOnce({response: {data: {errormsg: 'Cannot undo: 1 asset changed since the import (alpha).'}}});
    render(<Import client={client} type={TYPE} />);
    const earlier = await screen.findByRole('region', {name: 'Earlier imports'});
    expect(await within(earlier).findByText('taken back')).toBeInTheDocument();
    expect(within(earlier).getAllByRole('button', {name: /Undo the import/})).toHaveLength(1);
    fireEvent.click(within(earlier).getByRole('button', {name: /Undo the import of 2026-12-01/}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot undo: 1 asset changed');
    fireEvent.click(within(earlier).getByRole('button', {name: /Undo the import of 2026-12-01/}));
    await waitFor(() => expect(client.undoImport).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole('status')).toHaveTextContent('The import was taken back.');
  });

  it('asks for a type first when none is chosen', () => {
    render(<Import client={importClient()} type={null} />);
    expect(screen.getByText(/Choose an asset type/)).toBeInTheDocument();
  });
});

describe('AssetDetails', () => {
  const Details = withTheme(AssetDetails);
  const asset = {id: 'a1', name: 'alpha', version: 3};
  function detailClient(over = {}) {
    return {
      asset: jest.fn().mockResolvedValue({...asset}),
      history: jest.fn().mockResolvedValue([
        {version: 3, changed_at: '2026-12-03', changed_by: 7, action: 'update', changes: {owner: ['bo', 'cy']}, snapshot: {deleted: false}},
        {version: 2, changed_at: '2026-12-02', changed_by: 7, action: 'update', changes: {owner: ['ann', 'bo']}, snapshot: {deleted: false}},
        {version: 1, changed_at: '2026-12-01', changed_by: 7, action: 'create', changes: {}, snapshot: {deleted: false}}]),
      relationships: jest.fn().mockResolvedValue({
        links: [{field: 'runs_on', label: 'Runs on', asset: {id: 'h', name: 'db-host-1', type: 'Host', type_id: 'th'}}],
        linked_from: [{field: 'backup', label: 'Backs up to', asset: {id: 'b', name: 'Billing', type: 'App', type_id: 'ta'}}]}),
      restoreVersion: jest.fn().mockResolvedValue({}), ...over,
    };
  }

  it('shows the history with who and what, and what the asset points to and is pointed to by', async () => {
    render(<Details client={detailClient()} asset={asset} onClose={jest.fn()} />);
    const history = await screen.findByRole('table', {name: 'Asset history'});
    expect(await within(history).findByText('update: owner: bo → cy')).toBeInTheDocument();
    expect(within(history).getByText('create: no field changed')).toBeInTheDocument();
    expect(await screen.findByText('Runs on: db-host-1 (Host)')).toBeInTheDocument();
    expect(screen.getByText('Billing (App) through Backs up to')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Bring back version 3'})).toBeNull();                  // the current version is not offered
  });

  it('brings an earlier version back with the version it read, and shows a refusal as the host wrote it', async () => {
    const client = detailClient();
    const onChanged = jest.fn();
    render(<Details client={client} asset={asset} onClose={jest.fn()} onChanged={onChanged} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Bring back version 2'}));
    await waitFor(() => expect(client.restoreVersion).toHaveBeenCalledWith('a1', 2, 3));
    expect(onChanged).toHaveBeenCalled();
    client.restoreVersion.mockRejectedValue({response: {data: {errormsg: 'This asset changed since you read it (now version 4).'}}});
    fireEvent.click(await screen.findByRole('button', {name: 'Bring back version 1'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('now version 4');
  });

  it('says when nothing is linked', async () => {
    render(<Details client={detailClient({relationships: jest.fn().mockResolvedValue({links: [], linked_from: []})})} asset={asset} onClose={jest.fn()} />);
    expect(await screen.findByText('Nothing is linked to or from this asset.')).toBeInTheDocument();
  });
});

describe('WorkNavigator and the surface', () => {
  beforeEach(() => workSelection.reset());
  const Navigator = withTheme(WorkNavigator);
  const Surface = withTheme(ProjectManagerSurface);

  it('lists Assets with each type and its count, and choosing a type tells the work area', async () => {
    const client = {types: jest.fn().mockResolvedValue([TYPE, {id: 't2', name: 'Domain', asset_count: 0, fields: []}])};
    render(<Navigator client={client} projectsClient={{listProjects: jest.fn().mockResolvedValue([])}} />);
    expect(await screen.findByRole('treeitem', {name: /Domain/})).toBeInTheDocument();
    expect(screen.getByRole('treeitem', {name: /Projects/})).toBeInTheDocument();
    expect(screen.getByRole('treeitem', {name: /Shared assets/})).toBeInTheDocument();
    expect(screen.getByRole('tree', {name: 'Work Navigator'})).toBeInTheDocument();
    act(() => { fireEvent.click(screen.getByRole('treeitem', {name: /Domain/})); });
    expect(workSelection.get()).toMatchObject({typeId: 't2', tab: 'assets'});
    act(() => { workSelection.changed(); });
    await waitFor(() => expect(client.types).toHaveBeenCalledTimes(2));                                   // counts follow changes
  });

  it('has a Projects root with Shared assets and one branch per project, each with its areas', async () => {
    const client = {types: jest.fn().mockResolvedValue([TYPE])};
    const projectsClient = {listProjects: jest.fn().mockResolvedValue([
      {project_id: 'p1', name: 'Migration', parent_project_id: null}, {project_id: 'p2', name: 'Cutover', parent_project_id: 'p1'}])};
    render(<Navigator client={client} projectsClient={projectsClient} />);
    fireEvent.click(await screen.findByRole('treeitem', {name: /Migration/}));
    act(() => { fireEvent.click(screen.getByRole('treeitem', {name: /Incidents/})); });
    expect(workSelection.get()).toMatchObject({projectId: 'p1', projectName: 'Migration', tab: 'incidents'});
    expect(screen.getByRole('treeitem', {name: /Cutover/})).toBeInTheDocument();             // a project inside a project is a branch of it
    act(() => { fireEvent.click(screen.getByRole('treeitem', {name: /Shared assets/})); });
    expect(workSelection.get()).toMatchObject({projectId: null, tab: 'assets'});
  });

  it('shows the Import tab for the type the navigator chose and hands the row chosen with Details to the right drawer', async () => {
    const assets = [{id: 'a1', name: 'alpha', values: {}, version: 1, status: {state: 'ok'}}];
    const client = {
      types: jest.fn().mockResolvedValue([TYPE]), assets: jest.fn().mockResolvedValue({total: 1, assets}),
      exportUrl: () => '/x.csv', asset: jest.fn().mockResolvedValue(assets[0]), history: jest.fn().mockResolvedValue([]),
      relationships: jest.fn().mockResolvedValue({links: [], linked_from: []}),
      importBatches: jest.fn().mockResolvedValue([]), importPreview: jest.fn(),
    };
    workSelection.set({tab: 'assets'});
    render(<Surface client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('button', {name: 'Details of alpha'}));
    await waitFor(() => expect(workSelection.get().asset?.id).toBe('a1'));
    expect(screen.queryByRole('region', {name: 'Details of alpha'})).toBeNull();
    act(() => workSelection.set({tab: 'import'}));
    expect(await screen.findByText('Import into Server')).toBeInTheDocument();
    expect(client.importBatches).toHaveBeenCalledWith('t1');
    expect(screen.queryByRole('table', {name: 'Server assets'})).toBeNull();
  });
});
