/*
 * NativeDataImport: read a native data SBN, preview the typed import for a captured table, prepare a review and apply it once. The host decides every rule;
 * these tests check what the person sees and which actions the component posts.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/integrations/ddn', () => ({DDNViewerSurface: () => <div data-testid="ddn-viewer" />}));

import NativeDataImport from 'sources/Dialogs/NativeDataImport';

const Import = withTheme(NativeDataImport);
const OBJECTS = [{kind: 'table', resource_id: 'r1', path: ['public', 'orders'], name: 'orders'}, {kind: 'view', resource_id: 'r2', name: 'v'}];
const PLAN = {layout: {path: ['public', 'orders'], native_version: '16.2'}, row_count: 3, source_coverage: {partial: true}, warnings: ['Column total is rounded'],
  ready_for_review: true, execution_sha256: 'abc'};
const REVIEW = {review_id: 'rev1', review_digest: 'dig', state: 'reviewed'};

function file(text) {
  const f = new File([text], 'data.sbnd');
  f.text = () => Promise.resolve(text);
  return f;
}

async function previewed(post) {
  render(<Import post={post} databaseTargetId="t1" engine="postgresql" objects={OBJECTS} />);
  fireEvent.change(screen.getByLabelText('postgresql native data SBN'), {target: {files: [file('ddn text')]}});
  await waitFor(() => expect(screen.getByRole('combobox', {name: 'Native destination table'})).not.toHaveAttribute('aria-disabled', 'true'));
  fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Native destination table'}));
  fireEvent.click(await screen.findByRole('option', {name: 'public.orders'}));
  await waitFor(() => expect(screen.getByRole('button', {name: 'Preview typed import'})).toBeEnabled());
  fireEvent.click(screen.getByRole('button', {name: 'Preview typed import'}));
  await screen.findByText(/Exact postgresql version: 16.2. Rows: 3./);
}

describe('NativeDataImport', () => {
  beforeEach(() => { Object.defineProperty(window, 'innerHeight', {configurable: true, value: 1200}); });

  it('previews the typed import with the destination, the partial-source warning and the host warnings, offering only tables as destinations', async () => {
    const post = jest.fn().mockResolvedValue(PLAN);
    await previewed(post);
    expect(post).toHaveBeenCalledWith({action: 'postgresql_data_plan', request: {database_target_id: 't1', source: 'ddn text', resource_id: 'r1'}});
    expect(screen.getByText('The source contains a bounded sample; additional source rows are omitted.')).toBeInTheDocument();
    expect(screen.getByText('Column total is rounded')).toBeInTheDocument();
    expect(screen.getByTestId('ddn-viewer')).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Native destination table'}));
    expect(screen.queryByRole('option', {name: 'v'})).not.toBeInTheDocument();
  });

  it('prepares the review with the plan digest and applies only after the person confirms', async () => {
    const post = jest.fn().mockResolvedValueOnce(PLAN).mockResolvedValueOnce(REVIEW).mockResolvedValueOnce({...REVIEW, state: 'applied', outcome: {rows: 3}});
    await previewed(post);
    fireEvent.click(screen.getByRole('button', {name: 'Prepare typed data review'}));
    await screen.findByText('Receipt rev1: reviewed.');
    expect(post).toHaveBeenLastCalledWith({action: 'postgresql_data_review', request: {database_target_id: 't1', source: 'ddn text', resource_id: 'r1', execution_sha256: 'abc'}});
    expect(screen.getByRole('button', {name: 'Import and commit once'})).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Insert and commit these reviewed rows'));
    fireEvent.click(screen.getByRole('button', {name: 'Import and commit once'}));
    await screen.findByText('Receipt rev1: applied.');
    expect(post).toHaveBeenLastCalledWith({action: 'postgresql_data_apply', request: {database_target_id: 't1', review_id: 'rev1', review_digest: 'dig', confirmed: true}});
  });

  it('shows the host refusal as an error and keeps the preview disabled until a file and a table are chosen', async () => {
    const post = jest.fn().mockRejectedValue({response: {data: {errormsg: 'Receipts are not available'}}});
    render(<Import post={post} databaseTargetId="t1" engine="duckdb" objects={OBJECTS} />);
    expect(screen.getByRole('button', {name: 'Preview typed import'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Load data receipts'}));
    await screen.findByText('Receipts are not available');
    expect(post).toHaveBeenCalledWith({action: 'duckdb_data_receipts', request: {database_target_id: 't1'}});
  });
});
