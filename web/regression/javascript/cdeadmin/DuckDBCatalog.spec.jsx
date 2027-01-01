import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import DuckDBCatalog from 'sources/Dialogs/DuckDBCatalog';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/primitives/StructuredField', () => {
  const React = require('react');
  // The real editor has its own spec; here the screen is checked for what it sends,
  // so the editor is a plain text box carrying the JSON.
  const StructuredField = ({label, value, onChange}) => React.createElement('textarea',
    {'aria-label': label, value: value ?? '', onChange});
  return {StructuredField, default: StructuredField};
});


let viewer;
jest.mock('sources/cdeadmin_ui/integrations/ddn', () => ({
  DDNViewerSurface: props => {viewer = props; return <div>Native SBN viewer</div>;},
  DDNDesignerSurface: props => <div>Native SBN designer
    <button onClick={() => props.onReady({snapshot: () => ({...props.snapshot,
      files: {'catalog.sbnd': 'authored native facts'}})})}>Prepare SBN draft</button>
  </div>,
}));
jest.mock('sources/cdeadmin_ui/data/PagedDataGrid', () => function MockGrid(props) {
  return <div aria-label={props['aria-label']}>{props.rows.length} changes</div>;
});
const Component = withTheme(DuckDBCatalog);
const snapshot = {format: 'ddn-source-workspace@1', entry: 'catalog.sbnd', view: 'inventory_1',
  files: {'catalog.sbnd': 'native metadata'}};
const capture = {snapshot, views: [{id: 'inventory_1', label: 'Native inventory', entry: 'catalog.sbnd'}],
  provenance: {objects: 2, coverage: 'partial', warnings: ['Visibility is partial']}};

describe('DuckDB native catalog form', () => {
  it('binds the registered database and shows the public SBN viewer', async () => {
    const post = jest.fn().mockResolvedValue(capture);
    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');
    expect(post).toHaveBeenCalledWith({action: 'duckdb_catalog_export', request: {
      database_target_id: 'owned-duckdb-file', include_system: false}});
    expect(viewer.snapshot.files).toEqual(snapshot.files);
    expect(viewer.presentation).toBe(true);
    expect(screen.getByText('SR-F-010000')).toBeVisible();
    expect(screen.getByText('Visibility is partial')).toBeVisible();
  });

  it('drops a late capture when the selected file changes', async () => {
    let finish;
    const post = jest.fn().mockImplementation(() => new Promise(resolve => {finish = resolve;}));
    const mounted = render(<Component post={post} databaseTargetId="old-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    mounted.rerender(<Component post={post} databaseTargetId="new-file" />);
    await act(async () => {finish(capture);});
    await waitFor(() => expect(screen.getByRole('button', {name: 'Capture metadata'})).toBeEnabled());
    expect(screen.queryByText('Native SBN viewer')).not.toBeInTheDocument();
  });

  it('captures selected native relation data with an explicit row budget', async () => {
    const catalog = {...capture, objects: [{resource_id: 'native-table', kind: 'table',
      path: ['owned', 'main', 'facts']}]};
    const data = {snapshot: {...snapshot, view: 'result_1'},
      views: [{id: 'result_1', label: 'Data page 1', entry: 'catalog.sbnd'}],
      acquisition: {rows: 1, relation: 'facts', mode: 'sample'}, warnings: []};
    const post = jest.fn().mockResolvedValueOnce(catalog).mockResolvedValueOnce(data);
    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');
    fireEvent.change(screen.getByRole('spinbutton', {name: 'Data row budget'}), {target: {value: '3'}});
    fireEvent.click(screen.getByRole('button', {name: 'Capture selected data'}));
    await screen.findByText(/Captured 1 visible rows from facts/);
    expect(post).toHaveBeenLastCalledWith({action: 'duckdb_data_capture', request: {
      database_target_id: 'owned-duckdb-file', resource_id: 'native-table', mode: 'sample', row_limit: 3}});
    expect(viewer.snapshot.view).toBe('result_1');
  });

  it('opens the DuckDB designer and reads only its file-scoped design revision', async () => {
    const post = jest.fn().mockResolvedValueOnce(capture).mockResolvedValueOnce({version: 0,
      assetRef: {assetVersion: 0}});
    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');
    fireEvent.click(screen.getByRole('button', {name: 'Check saved catalog design'}));
    await waitFor(() => expect(post).toHaveBeenLastCalledWith({action: 'duckdb_design_read',
      request: {kind: 'catalog', database_target_id: 'owned-duckdb-file'}}));
    fireEvent.click(screen.getByRole('button', {name: 'Edit catalog design in SBN'}));
    expect(screen.getByText('SR-F-010004')).toBeVisible();
    expect(screen.getByText('Native SBN designer')).toBeVisible();
  });

  it('previews native differences only with an explicit edited baseline', async () => {
    const preview = {operations: [{resource_id: 't', name: 't', operation: 'create', source: 'CREATE TABLE t(x INT)'}],
      blockers: [], conflicts: [], ignored: [], executed: false};
    const post = jest.fn().mockResolvedValueOnce(capture).mockResolvedValueOnce(preview);
    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');
    expect(screen.getByRole('button', {name: 'Preview native changes'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Edit catalog design in SBN'}));
    fireEvent.click(screen.getByRole('button', {name: 'Prepare SBN draft'}));
    fireEvent.click(screen.getByRole('button', {name: 'Use design for native review'}));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', {name: 'Preview native changes'}));
    await waitFor(() => expect(post).toHaveBeenLastCalledWith({action: 'duckdb_schema_plan', request: {
      database_target_id: 'owned-duckdb-file', baseline: JSON.stringify(snapshot),
      desired: JSON.stringify({...snapshot, files: {'catalog.sbnd': 'authored native facts'}})}}));
    expect(screen.getByText(/Native preview only; no SQL was executed/)).toBeVisible();
  });

  it('requires a durable one-statement review and explicit apply confirmation', async () => {
    const preview = {operations: [{resource_id: 't', name: 't', operation: 'create', source: 'CREATE TABLE t(x INT)'}],
      blockers: [], conflicts: [], ignored: [], application_supported: true, execution_sha256: 'sha'};
    const receipt = {review_id: 'review-1', review_digest: 'digest-1', state: 'reviewed'};
    const applied = {...receipt, state: 'committed', outcome: {rediscovery_verified: true}};
    const post = jest.fn().mockResolvedValueOnce(capture).mockResolvedValueOnce(preview)
      .mockResolvedValueOnce(receipt).mockResolvedValueOnce(applied);
    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');
    fireEvent.click(screen.getByRole('button', {name: 'Edit catalog design in SBN'}));
    fireEvent.click(screen.getByRole('button', {name: 'Prepare SBN draft'}));
    fireEvent.click(screen.getByRole('button', {name: 'Use design for native review'}));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', {name: 'Preview native changes'}));
    await screen.findByRole('button', {name: 'Prepare native change review'});
    fireEvent.click(screen.getByRole('button', {name: 'Prepare native change review'}));
    await screen.findByText(/Native receipt review-1: reviewed/);
    expect(post).toHaveBeenLastCalledWith({action: 'duckdb_schema_review', request: {
      database_target_id: 'owned-duckdb-file', baseline: JSON.stringify(snapshot),
      desired: JSON.stringify({...snapshot, files: {'catalog.sbnd': 'authored native facts'}}),
      execution_sha256: 'sha'}});
    expect(screen.getByRole('button', {name: 'Apply reviewed change'})).toBeDisabled();
    fireEvent.click(screen.getByRole('checkbox', {name: 'Confirm this reviewed DuckDB change'}));
    fireEvent.click(screen.getByRole('button', {name: 'Apply reviewed change'}));
    await screen.findByText(/Native receipt review-1: committed/);
    expect(post).toHaveBeenLastCalledWith({action: 'duckdb_schema_apply', request: {
      database_target_id: 'owned-duckdb-file', review_id: 'review-1', review_digest: 'digest-1', confirmed: true}});
  });

  it('stages general table rebuild and macro default preservation overrides into schema plan and review', async () => {
    const catalogWithTable = {
      ...capture,
      objects: [{resource_id: 'table:owned.main.facts', kind: 'table', path: ['owned', 'main', 'facts']}],
    };
    const preview = {
      operations: [{resource_id: 'table:owned.main.facts', name: 'facts', operation: 'rebuild', source: 'CREATE TABLE ...'}],
      blockers: [],
      conflicts: [],
      ignored: [],
      application_supported: true,
      execution_sha256: 'rebuild-sha',
    };
    const receipt = {review_id: 'rev-gen-1', review_digest: 'dig-gen-1', state: 'reviewed'};
    const post = jest.fn()
      .mockResolvedValueOnce(catalogWithTable)
      .mockResolvedValueOnce(preview)
      .mockResolvedValueOnce(receipt);

    render(<Component post={post} databaseTargetId="owned-duckdb-file" />);
    fireEvent.click(screen.getByRole('button', {name: 'Capture metadata'}));
    await screen.findByText('Native SBN viewer');

    fireEvent.click(screen.getByRole('button', {name: 'Edit catalog design in SBN'}));
    fireEvent.click(screen.getByRole('button', {name: 'Prepare SBN draft'}));
    fireEvent.click(screen.getByRole('button', {name: 'Use design for native review'}));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());

    fireEvent.click(screen.getByRole('checkbox', {name: 'Acknowledge conversion loss'}));
    fireEvent.click(screen.getByRole('checkbox', {name: 'Acknowledge catalog tag loss'}));
    fireEvent.change(screen.getByRole('textbox', {name: 'Column conversions'}), {
      target: {value: '{"amount": "CAST(\\"amount\\" AS BIGINT)"}'},
    });
    fireEvent.click(screen.getByRole('button', {name: 'Stage preservation override'}));
    await screen.findByLabelText('Staged DuckDB preservation overrides');

    fireEvent.click(screen.getByRole('button', {name: 'Preview native changes'}));
    await screen.findByRole('button', {name: 'Prepare native change review'});
    const expectedOverrides = {
      'table:owned.main.facts': {
        action: 'rebuild-table-general',
        complete_definition_confirmed: true,
        preserve_rows_confirmed: true,
        loss_acknowledged: true,
        tag_loss_acknowledged: true,
        column_conversions: {amount: 'CAST("amount" AS BIGINT)'},
      },
    };
    expect(post).toHaveBeenLastCalledWith({
      action: 'duckdb_schema_plan',
      request: {
        database_target_id: 'owned-duckdb-file',
        baseline: JSON.stringify(snapshot),
        desired: JSON.stringify({...snapshot, files: {'catalog.sbnd': 'authored native facts'}}),
        preservation_overrides: expectedOverrides,
      },
    });

    fireEvent.click(screen.getByRole('button', {name: 'Prepare native change review'}));
    await screen.findByText(/Native receipt rev-gen-1: reviewed/);
    expect(post).toHaveBeenLastCalledWith({
      action: 'duckdb_schema_review',
      request: {
        database_target_id: 'owned-duckdb-file',
        baseline: JSON.stringify(snapshot),
        desired: JSON.stringify({...snapshot, files: {'catalog.sbnd': 'authored native facts'}}),
        execution_sha256: 'rebuild-sha',
        preservation_overrides: expectedOverrides,
      },
    });
  });
});
