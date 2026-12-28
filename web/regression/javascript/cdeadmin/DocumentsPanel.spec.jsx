/*
 * The Markdown documents screen (docs/DESIGN_PLANNING.md DP-DOC-04, 05, 07, DP-D23): the formatting buttons, the live preview drawn from the host's blocks with a broken
 * link marked broken, saving as a project asset with the version it read, publishing as a file and searching. Every answer is the host's, mocked here.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import DocumentsPanel from 'sources/cdeadmin_ui/modules/design_planning/DocumentsPanel';
import {applyFormat, documentRequest, insertLink, slug} from 'sources/cdeadmin_ui/modules/design_planning/documentsModel';

const Screen = withTheme(DocumentsPanel);
const PREVIEW = {
  blocks: [{t: 'heading', level: 1, children: [{t: 'text', text: 'Runbook'}]},
    {t: 'paragraph', children: [{t: 'text', text: 'See '}, {t: 'ref', kind: 'model', name: 'Shop'}, {t: 'text', text: ' and '}, {t: 'ref', kind: 'model', name: 'Gone'}, {t: 'bold', children: [{t: 'text', text: 'now'}]}]},
    {t: 'text-unknown'}],
  links: {'model:Shop': {state: 'ok'}, 'model:Gone': {state: 'broken', reason: 'There is no model with that name in this project.'}},
  broken: ['model:Gone'], outline: [], words: 5,
};
const assets = (over = {}) => ({
  listProjects: jest.fn().mockResolvedValue([{project_id: 'p1', name: 'Shop project'}]),
  project: jest.fn().mockResolvedValue({assets: [{asset_id: 'a1', asset_type: 'cdeadmin.markdown-document.v1', name: 'Runbook'}, {asset_id: 'n1', asset_type: 'cdeadmin.sql-notebook.v1', name: 'Notebook'}]}),
  asset: jest.fn().mockResolvedValue({version: 4, name: 'Runbook', content: {format: 'scratchrobin.markdown-document@1', text: '# Runbook'}}),
  saveAsset: jest.fn().mockResolvedValue({version: 5}),
  ...over,
});
const client = () => ({
  documentsPreview: jest.fn().mockResolvedValue(PREVIEW),
  documentsPublish: jest.fn().mockResolvedValue({filename: 'Runbook.md', content_type: 'text/markdown', data_base64: btoa('# Runbook')}),
  documentsSearch: jest.fn().mockResolvedValue({results: [{kind: 'document', title: 'Runbook', where: 'text', excerpt: 'Restart billing'}]}),
});

describe('the document model', () => {
  it('wraps the selection, prefixes lines, inserts a table and a link, and builds the asset request', () => {
    expect(applyFormat('a bold b', 2, 6, 'bold')).toEqual({text: 'a **bold** b', start: 4, end: 8});
    expect(applyFormat('x', 1, 1, 'bold').text).toBe('x**bold**');
    expect(applyFormat('one\ntwo', 0, 7, 'bullet').text).toBe('- one\n- two');
    expect(applyFormat('', 0, 0, 'table').text).toContain('| --- | --- |');
    expect(applyFormat('t', 0, 1, 'nope').text).toBe('t');
    expect(insertLink('See .', 4, 4, 'model', 'Shop').text).toBe('See [[model:Shop]].');
    expect(slug('  Run book: v2! ')).toBe('run-book-v2');
    expect(documentRequest('Run book', 'x', 3)).toMatchObject({asset_type: 'cdeadmin.markdown-document.v1', path: 'documents/run-book.md', expected_version: 3, content: {text: 'x'}});
  });
});

describe('DocumentsPanel', () => {
  it('draws the host blocks, marks a broken link broken with its reason, and offers only documents', async () => {
    render(<Screen client={client()} assets={assets()} />);
    expect(await screen.findByText('Runbook', {selector: 'h1'})).toBeInTheDocument();
    const broken = await screen.findByText(/Gone \(broken\)/);
    expect(broken).toHaveAttribute('title', 'There is no model with that name in this project.');
    expect(screen.getByTestId('broken-links')).toHaveTextContent('model:Gone');
    expect(screen.queryByText('Notebook')).toBeNull();
  });

  it('opens a document, saves it with the version it read, then publishes the saved text as a file', async () => {
    const c = client();
    const a = assets();
    global.URL.createObjectURL = jest.fn(() => 'blob:x');
    global.URL.revokeObjectURL = jest.fn();
    const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    render(<Screen client={c} assets={a} />);
    await waitFor(() => expect(a.project).toHaveBeenCalled());
    const text = await screen.findByLabelText('Document text');
    fireEvent.change(screen.getByLabelText('Document name'), {target: {value: 'Runbook'}});
    fireEvent.change(text, {target: {value: '# Runbook\n\nMore.'}});
    expect(screen.getByRole('button', {name: 'PDF'})).toBeDisabled();                    // unsaved text is not published
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(a.saveAsset).toHaveBeenCalledTimes(1));
    expect(a.saveAsset.mock.calls[0][2]).toMatchObject({expected_version: 0, name: 'Runbook', content: {text: '# Runbook\n\nMore.'}});
    expect(await screen.findByText('Saved version 5.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Markdown'}));
    await waitFor(() => expect(c.documentsPublish).toHaveBeenCalledWith('p1', {document_id: expect.any(String), format: 'markdown'}));
    expect(await screen.findByText('Wrote Runbook.md. Nothing was sent.')).toBeInTheDocument();
    expect(click).toHaveBeenCalledTimes(1);
    click.mockRestore();
  });

  it('inserts a link at the caret and searches', async () => {
    const c = client();
    render(<Screen client={c} assets={assets()} />);
    const text = await screen.findByLabelText('Document text');
    fireEvent.change(screen.getByLabelText('Link name'), {target: {value: 'Shop'}});
    fireEvent.click(screen.getByRole('button', {name: 'Insert link'}));
    await waitFor(() => expect(text.value).toContain('[[model:Shop]]'));
    fireEvent.change(screen.getByLabelText('Search documents and dictionary'), {target: {value: 'billing'}});
    fireEvent.click(screen.getByRole('button', {name: 'Search'}));
    expect(await screen.findByText(/Runbook \(text\): Restart billing/)).toBeInTheDocument();
    expect(c.documentsSearch).toHaveBeenCalledWith('p1', {q: 'billing'});
  });
});
