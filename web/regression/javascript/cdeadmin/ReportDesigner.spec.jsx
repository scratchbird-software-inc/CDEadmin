/*
 * The report template designer, the Report Navigator and the Reporting surface (docs/REPORTING.md RP-TPL). The host validates and keeps every template
 * (tools/tests/test_report_templates.py, test_report_template_store.py); these tests check what the person sees and which calls the screens make.
 */
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import TemplateDesigner from 'sources/cdeadmin_ui/modules/reporting/TemplateDesigner';
import ReportNavigator from 'sources/cdeadmin_ui/modules/reporting/ReportNavigator';
import ReportingSurface from 'sources/cdeadmin_ui/modules/reporting/ReportingSurface';
import {reportSelection} from 'sources/cdeadmin_ui/modules/reporting/reportSelection';
import ReportRightDrawer from 'sources/cdeadmin_ui/modules/reporting/ReportRightDrawer';
import {reportCommands} from 'sources/cdeadmin_ui/modules/reporting/reportCommands';

const CATALOG = {block_types: [], classifications: ['Public', 'Internal', 'Confidential'], formats: ['text', 'number', 'date', 'percent'],
  asset_types: [{name: 'Server', fields: ['Owner', 'Expires']}]};

const baseTemplate = () => ({
  schema: 'cdeadmin.report-template.v1', name: 'Estate summary', description: '', classification: null,
  parameters: [{key: 'period', label: 'Period', type: 'text', required: false, default: 'Last week'}],
  style: {sans: 'Arial', serif: 'Georgia', body_size: 11, heading_scale: 1.25, colour: '#1f2937', spacing: 'normal'},
  header: {left: [], centre: [], right: []}, footer: {left: [], centre: [], right: [{field: 'page'}]},
  samples: {hosts: {columns: ['host', 'team'], rows: [['db-1', 'core']]}},
  blocks: [{id: 'h1', type: 'heading', level: 1, text: [{text: 'Summary'}], sensitive: false},
    {id: 't1', type: 'table', source: {kind: 'sample', name: 'hosts'}, columns: [{field: 'host', label: 'host', format: 'text', align: 'left'}], sort: [], group_by: null,
      totals: [], caption: '', max_rows: 200, sensitive: false}],
});
const record = (over = {}) => ({id: 'r1', name: 'Estate summary', status: 'WIP', version: 1, revision: 3, owner_id: 7, can_edit: true, can_approve: false, versions: [],
  template: baseTemplate(), updated_at: '2026-12-06T09:00:00Z', blocks: 2, ...over});

function makeClient(over = {}) {
  const current = record();
  return {
    get: jest.fn().mockResolvedValue(current),
    save: jest.fn().mockImplementation(async (id, template, revision) => ({...current, template, revision: revision + 1})),
    setStatus: jest.fn().mockImplementation(async (id, to, revision) => ({...current, status: to, revision: revision + 1})),
    duplicate: jest.fn().mockResolvedValue({id: 'r2'}), remove: jest.fn().mockResolvedValue({deleted: 'r1'}),
    preview: jest.fn().mockResolvedValue({html: '<p>Hello preview</p>', markdown: 'Hello', found: {gaps: 1, prompts: 2, sensitive: 0, notes: ['The source has no column x.']},
      sensitive: [{id: 'b', type: 'table', path: []}], needed_prompts: ['p1']}),
    exportUrl: (id) => `/cdeadmin/reports/templates/${id}/export`,
    list: jest.fn().mockResolvedValue({items: [{id: 'r1', name: 'Estate summary', status: 'WIP', version: 1, blocks: 2, updated_at: '2026-12-06'}], can_edit: true, can_approve: true}),
    catalog: jest.fn().mockResolvedValue(CATALOG), create: jest.fn().mockResolvedValue({id: 'r9'}), importText: jest.fn().mockResolvedValue({id: 'r8'}),
    ...over,
  };
}

const Designer = withTheme(TemplateDesigner);
const choose = (label, option) => {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: option}));
};
async function open(client, props = {}) {
  render(<Designer client={client} templateId="r1" catalog={CATALOG} {...props} />);
  await screen.findByTestId('template-designer');
}

describe('TemplateDesigner: the blocks', () => {
  it('shows the template name, its status and version, and the blocks as typed forms', async () => {
    await open(makeClient());
    expect(screen.getByLabelText('Status')).toHaveTextContent('Work in progress · version 1 · revision 3');
    expect(screen.getByRole('list', {name: 'Blocks'})).toBeInTheDocument();
    expect(screen.getByRole('listitem', {name: 'Heading 1'})).toHaveTextContent('Summary');
    expect(screen.getByRole('listitem', {name: 'Table 2'})).toHaveTextContent('1 columns');
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();                                     // nothing changed yet
  });

  it('edits a heading\'s text and saves the whole template with the revision it read', async () => {
    const client = makeClient();
    const onChanged = jest.fn();
    await open(client, {onChanged});
    fireEvent.change(screen.getByLabelText('Heading text: text 1'), {target: {value: 'Estate summary'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(client.save).toHaveBeenCalled());
    const [id, sent, revision] = client.save.mock.calls[0];
    expect([id, revision]).toEqual(['r1', 3]);
    expect(sent.blocks[0].text).toEqual([{text: 'Estate summary'}]);
    expect(await screen.findByText('Saved.')).toBeInTheDocument();
    expect(onChanged).toHaveBeenCalled();
  });

  it('picks a field instead of typing one, adds and moves blocks, and removes one', async () => {
    const client = makeClient();
    await open(client);
    fireEvent.click(screen.getByRole('button', {name: 'Heading text: add field'}));
    choose('Heading text: field 2', 'Parameter: Period');
    fireEvent.click(screen.getByRole('button', {name: 'Move Table 2 up'}));
    expect(screen.getByRole('listitem', {name: 'Table 1'})).toBeInTheDocument();
    choose('Add a block', 'Page break');
    fireEvent.click(screen.getByRole('button', {name: 'Add the block'}));
    expect(await screen.findByRole('listitem', {name: 'Page break 3'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Remove Page break 3'}));
    expect(screen.queryByRole('listitem', {name: 'Page break 3'})).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(client.save).toHaveBeenCalled());
    const blocks = client.save.mock.calls[0][1].blocks;
    expect(blocks.map((b) => b.type)).toEqual(['table', 'heading']);
    expect(blocks[1].text[1]).toEqual({field: 'param:period'});
  });

  it('adds a table with its own sample data when the template has none, and a conditional holds blocks inside it', async () => {
    const client = makeClient({get: jest.fn().mockResolvedValue(record({template: {...baseTemplate(), samples: {}, blocks: []}}))});
    await open(client);
    choose('Add a block', 'Table');
    fireEvent.click(screen.getByRole('button', {name: 'Add the block'}));
    expect(await screen.findByRole('listitem', {name: 'Table 1'})).toBeInTheDocument();
    choose('Add a block', 'Show only if');
    fireEvent.click(screen.getByRole('button', {name: 'Add the block'}));
    const holder = await screen.findByRole('listitem', {name: 'Show only if 2'});
    expect(within(holder).getByText('Show these blocks when')).toBeInTheDocument();
    choose('Add a block inside Show only if 2', 'Text');
    expect(await within(holder).findByRole('listitem', {name: 'Text 1'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(client.save).toHaveBeenCalled());
    const sent = client.save.mock.calls[0][1];
    expect(Object.keys(sent.samples)).toEqual(['sample_data']);
    expect(sent.blocks[1].blocks[0].type).toBe('text');
  });

  it('shows the host\'s refusal with where the template is wrong, and keeps the edits', async () => {
    const client = makeClient({save: jest.fn().mockRejectedValue({response: {status: 400, data: {errormsg: 'blocks[2].alt: is required.', path: 'blocks[2].alt'}}})});
    await open(client);
    fireEvent.change(screen.getByLabelText('Heading text: text 1'), {target: {value: 'Changed'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('blocks[2].alt: is required. (blocks[2].alt)');
    expect(screen.getByLabelText('Heading text: text 1')).toHaveValue('Changed');
  });
});

describe('TemplateDesigner: status, locks and permissions', () => {
  it('moves a template on only after it is saved, and shows approval only to an approver', async () => {
    const client = makeClient();
    await open(client);
    fireEvent.change(screen.getByLabelText('Heading text: text 1'), {target: {value: 'Changed'}});
    expect(screen.getByRole('button', {name: 'Mark as draft'})).toBeDisabled();
    expect(screen.getByText('Save your changes before changing the status.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Mark as draft'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Mark as draft'}));
    await waitFor(() => expect(client.setStatus).toHaveBeenCalledWith('r1', 'DRAFT', 4));
  });

  it('does not edit a template that is awaiting approval, and an approver may approve it', async () => {
    const client = makeClient({get: jest.fn().mockResolvedValue(record({status: 'PENDING', can_approve: true}))});
    await open(client);
    expect(screen.getByText(/awaiting approval and is not edited/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();
    expect(screen.getByLabelText('Template name')).toBeDisabled();
    expect(screen.queryByRole('button', {name: /Remove Heading/})).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Approve'}));
    await waitFor(() => expect(client.setStatus).toHaveBeenCalledWith('r1', 'APPROVED', 3));
    expect(screen.getByRole('button', {name: 'Delete'})).toBeDisabled();
  });

  it('says that editing an approved template starts the next version, and a reader without the permission can only read', async () => {
    await open(makeClient({get: jest.fn().mockResolvedValue(record({status: 'APPROVED', version: 2}))}));
    expect(screen.getByText(/Editing starts the next version as work in progress/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Start a new version'})).toBeInTheDocument();
  });

  it('is read only without the permission to design', async () => {
    await open(makeClient({get: jest.fn().mockResolvedValue(record({can_edit: false}))}));
    expect(screen.getByText(/Designing needs the permission/)).toBeInTheDocument();
    expect(screen.getByLabelText('Template name')).toBeDisabled();
    expect(screen.queryByRole('button', {name: 'Add the block'})).toBeNull();
    expect(screen.getByRole('button', {name: 'Duplicate'})).toBeDisabled();
  });

  it('duplicates with a name the person chooses, exports as a file, and deletes only after a second click', async () => {
    const client = makeClient();
    const onOpen = jest.fn(); const onClose = jest.fn();
    await open(client, {onOpen, onClose});
    expect(screen.getByRole('link', {name: 'Export file'})).toHaveAttribute('href', '/cdeadmin/reports/templates/r1/export');
    fireEvent.click(screen.getByRole('button', {name: 'Duplicate'}));
    fireEvent.change(screen.getByLabelText('Name of the copy'), {target: {value: 'Estate copy'}});
    fireEvent.click(screen.getByRole('button', {name: 'Make the copy'}));
    await waitFor(() => expect(client.duplicate).toHaveBeenCalledWith('r1', 'Estate copy'));
    expect(onOpen).toHaveBeenCalledWith('r2');
    fireEvent.click(screen.getByRole('button', {name: 'Delete'}));
    expect(client.remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', {name: 'Confirm: delete this template'}));
    await waitFor(() => expect(client.remove).toHaveBeenCalledWith('r1', 3));
    expect(onClose).toHaveBeenCalled();
  });
});

describe('TemplateDesigner: parameters, page, samples, preview', () => {
  it('edits parameters and the page, and keeps a sample data set in use from being removed', async () => {
    const client = makeClient();
    await open(client);
    fireEvent.click(screen.getByRole('tab', {name: 'Parameters'}));
    fireEvent.change(screen.getByLabelText('Label'), {target: {value: 'Reporting period'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add parameter'}));
    expect(screen.getByRole('group', {name: 'Parameter 2'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Page'}));
    choose('Classification', 'Confidential');
    expect(screen.getByText(/Page numbers and the layout of these bands apply when the paginated formats/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Sample data'}));
    expect(screen.getByRole('button', {name: 'Remove sample data hosts'})).toBeDisabled();
    expect(screen.getByText('used by a block')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Rows of sample data hosts'), {target: {value: 'host\tteam\ndb-9\tdata\ndb-8\tcore'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(client.save).toHaveBeenCalled());
    const sent = client.save.mock.calls[0][1];
    expect(sent.parameters[0].label).toBe('Reporting period');
    expect(sent.parameters).toHaveLength(2);
    expect(sent.classification).toBe('Confidential');
    expect(sent.samples.hosts).toEqual({columns: ['host', 'team'], rows: [['db-9', 'data'], ['db-8', 'core']]});
  });

  it('previews the template as it is now, in a sandboxed frame, and says what it found', async () => {
    const client = makeClient();
    await open(client);
    fireEvent.change(screen.getByLabelText('Heading text: text 1'), {target: {value: 'Unsaved heading'}});
    fireEvent.click(screen.getByRole('tab', {name: 'Preview'}));
    fireEvent.click(screen.getByRole('button', {name: 'Show preview'}));
    const frame = await screen.findByTitle('Report preview');
    expect(frame).toHaveAttribute('sandbox', '');
    expect(frame.getAttribute('srcdoc')).toBe('<p>Hello preview</p>');
    expect(screen.getByRole('status')).toHaveTextContent('1 gap, 2 prompted fields, 1 sensitive block, 1 needed before sending.');
    expect(screen.getByText('The source has no column x.')).toBeInTheDocument();
    const [template, options] = client.preview.mock.calls[0];
    expect(template.blocks[0].text[0].text).toBe('Unsaved heading');
    expect(options).toMatchObject({mode: 'sample', includeSensitive: false, version: 1});
    choose('Data', 'Real data (what you may read)');
    fireEvent.click(screen.getByLabelText('Include sensitive blocks'));
    fireEvent.change(screen.getByLabelText('Period'), {target: {value: 'Last month'}});
    fireEvent.click(screen.getByRole('button', {name: 'Show preview'}));
    await waitFor(() => expect(client.preview).toHaveBeenCalledTimes(2));
    expect(client.preview.mock.calls[1][1]).toMatchObject({mode: 'data', includeSensitive: true, parameters: {period: 'Last month'}});
  });

  it('shows a preview refusal with the path', async () => {
    const client = makeClient({preview: jest.fn().mockRejectedValue({response: {status: 400, data: {errormsg: 'Period must be one of its choices.', path: 'parameters.period'}}})});
    await open(client);
    fireEvent.click(screen.getByRole('tab', {name: 'Preview'}));
    fireEvent.click(screen.getByRole('button', {name: 'Show preview'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Period must be one of its choices. (parameters.period)');
  });
});

describe('Report Navigator and Reporting surface', () => {
  beforeEach(() => { reportSelection.reset(); reportSelection.set({tab: 'templates'}); });
  const Navigator = withTheme(ReportNavigator);
  const Surface = withTheme(ReportingSurface);

  it('lists the templates with their status and choosing one tells the work area, and follows changes', async () => {
    const client = makeClient();
    render(<Navigator client={client} />);
    const row = await screen.findByRole('treeitem', {name: /Estate summary/});
    expect(row).toHaveTextContent('Work in progress v1');
    act(() => { fireEvent.click(row); });
    expect(reportSelection.get()).toMatchObject({templateId: 'r1', tab: 'templates'});
    act(() => { reportSelection.changed(); });
    await waitFor(() => expect(client.list).toHaveBeenCalledTimes(2));
  });

  it('is a library: filters with counts, a name search, and the items of the chosen filter', async () => {
    const client = makeClient({
      reports: jest.fn().mockResolvedValue({items: [{id: 'p1', name: 'Incident INC-14', status: 'DRAFT', version: 2}, {id: 'p2', name: 'Access review Q4', status: 'PENDING', version: 1},
        {id: 'p3', name: 'Asset register', status: 'WIP', version: 1}]}),
      schedules: jest.fn().mockResolvedValue({items: [{id: 's1', name: 'Weekly estate', kind: 'schedule'}]})});
    render(<Navigator client={client} />);
    const filter = (name) => screen.getByRole('treeitem', {name: new RegExp(`^${name}`)});
    await waitFor(() => expect(filter('Drafts')).toHaveTextContent('2'));
    expect(filter('Awaiting sign-off')).toHaveTextContent('1');
    expect(filter('Scheduled')).toHaveTextContent('1');
    act(() => { fireEvent.click(filter('Drafts')); });
    expect(reportSelection.get()).toMatchObject({filter: 'drafts', tab: 'reports', reportId: null});
    expect(await screen.findByRole('treeitem', {name: /Incident INC-14/})).toHaveTextContent('Draft v2');
    expect(screen.queryByRole('treeitem', {name: /Access review Q4/})).toBeNull();
    fireEvent.change(screen.getByLabelText('Find by name'), {target: {value: 'asset'}});
    expect(screen.queryByRole('treeitem', {name: /Incident INC-14/})).toBeNull();
    act(() => { fireEvent.click(screen.getByRole('treeitem', {name: /Asset register/})); });
    expect(reportSelection.get()).toMatchObject({reportId: 'p3', tab: 'reports'});
  });

  it('lists templates, makes a new one by name and opens it, imports a file, and opens one into the designer', async () => {
    const client = makeClient();
    render(<Surface client={client} />);
    expect(await screen.findByRole('table', {name: 'Templates'})).toHaveTextContent('Estate summary');
    fireEvent.change(screen.getByLabelText('New template'), {target: {value: 'Access review'}});
    fireEvent.click(screen.getByRole('button', {name: 'Create template'}));
    await waitFor(() => expect(client.create).toHaveBeenCalledWith('Access review'));
    await waitFor(() => expect(reportSelection.get().templateId).toBe('r9'));
    act(() => reportSelection.set({templateId: null}));
    const text = '{"name":"Imported"}';
    const file = new File([text], 'imported.report-template.json', {type: 'application/json'});
    file.text = () => Promise.resolve(text);
    fireEvent.change(await screen.findByLabelText('Choose a template file'), {target: {files: [file]}});
    await waitFor(() => expect(client.importText).toHaveBeenCalledWith(text));
    act(() => reportSelection.set({templateId: 'r1'}));
    expect(await screen.findByTestId('template-designer')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'All templates'})).toBeInTheDocument();
  });

  it('says a reader may only read, and shows the Home tab', async () => {
    const client = makeClient({list: jest.fn().mockResolvedValue({items: [], can_edit: false, can_approve: false})});
    render(<Surface client={client} />);
    expect(await screen.findByText(/Designing them needs the permission/)).toBeInTheDocument();
    expect(screen.getByText('No templates yet.')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Create template'})).toBeNull();
    expect(screen.getByRole('tab', {name: 'Templates'})).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', {name: 'Home'})).toHaveAttribute('aria-selected', 'false');
  });

  it('opens to the Home tab, first, so the module never starts on an empty area', async () => {
    reportSelection.reset();
    const client = makeClient({reports: jest.fn().mockResolvedValue({items: []}), schedules: jest.fn().mockResolvedValue({items: []}),
      delivery: jest.fn().mockResolvedValue({email: {enabled: false}, folder: {enabled: false}}), standard: jest.fn().mockResolvedValue({items: []})});
    render(<Surface client={client} />);
    expect(await screen.findByTestId('module-home-reporting')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')[0]).toHaveTextContent('Home');
    expect(screen.getByRole('tab', {name: 'Home'})).toHaveAttribute('aria-selected', 'true');
  });
});

describe('Report right drawer and selection', () => {
  beforeEach(() => { reportSelection.reset(); });
  const Drawer = withTheme(ReportRightDrawer);

  it('shows the sources and facts of the report open, and the part chosen', async () => {
    const report = {id: 'p1', status: 'DRAFT', version: 2, template_version: 3, as_of: '2026-12-27 09:00', unfilled_prompts: 1,
      parts: [{key: 'a', kind: 'table', origin: 'generated', source: 'Health Reporter', as_of: '09:00', sensitive: false, generated: {}},
        {key: 'b', kind: 'paragraph', origin: 'generated', edited: {runs: [{text: 'x'}]}, source: 'Incident record', as_of: '08:50', sensitive: true, generated: {}},
        {key: 'c', kind: 'gap', origin: 'generated', source: 'Backup log', generated: {text: 'none'}}]};
    reportSelection.set({tab: 'reports', reportId: 'p1', partKey: 'b'});
    render(<Drawer client={{report: jest.fn().mockResolvedValue(report)}} />);
    const sources = await screen.findByRole('table', {name: 'Sources'});
    expect(sources).toHaveTextContent('Health Reporter');
    expect(sources).toHaveTextContent('Backup log');
    expect(screen.getByText('Your edits').nextSibling).toHaveTextContent('1');
    expect(screen.getByText('Gaps').nextSibling).toHaveTextContent('1');
    expect(screen.getByText('Made').nextSibling).toHaveTextContent('Edited by you');
  });

  it('shows the template open and the block chosen', async () => {
    const record = {id: 'r1', status: 'WIP', version: 1, template: {blocks: [{id: 'b1', type: 'heading'}, {id: 'b2', type: 'text', sensitive: true}], parameters: [{key: 'p'}], samples: {}}};
    reportSelection.set({tab: 'templates', templateId: 'r1', blockId: 'b2'});
    render(<Drawer client={{get: jest.fn().mockResolvedValue(record)}} />);
    expect(await screen.findByText('Position')).toBeInTheDocument();
    expect(screen.getByText('Position').nextSibling).toHaveTextContent('2 of 2');
    expect(screen.getByText('Questions asked').nextSibling).toHaveTextContent('1');
  });

  it('chooses a block by its title and the icon-bar commands move and remove it', async () => {
    const client = makeClient({get: jest.fn().mockResolvedValue(record({template: {...baseTemplate(), blocks: [
      {id: 'k1', type: 'heading', level: 1, segments: [{kind: 'text', text: 'One'}]}, {id: 'k2', type: 'heading', level: 1, segments: [{kind: 'text', text: 'Two'}]}]}}))});
    render(withTheme(TemplateDesigner)({client, templateId: 'r1', catalog: CATALOG}));
    const second = await screen.findByRole('listitem', {name: 'Heading 2'});
    expect(reportCommands.has('template.block.up')).toBe(false);
    act(() => { fireEvent.click(second.firstChild); });
    expect(reportSelection.get().blockId).toBe('k2');
    await waitFor(() => expect(reportCommands.has('template.block.up')).toBe(true));
    expect(reportCommands.has('template.block.down')).toBe(false);
    act(() => { reportCommands.run('template.block.up'); });
    await waitFor(() => expect(screen.getAllByRole('listitem')[0]).toHaveAttribute('aria-current', 'true'));
    act(() => { reportCommands.run('template.block.remove'); });
    await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(1));
  });
});
