/*
 * ObjectPropertiesInspector: the rich properties of the object selected in the browser tree (comment, catalog attributes, structure, DDL, dependencies) read
 * from the host, with a customise dialog whose choices are saved back. The host builds the content; these tests check what the person sees and the calls made.
 */
import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/data/UnifiedDataGrid', () => ({__esModule: true, default: ({rows}) => <div data-testid="grid">{rows.length} rows</div>}));
jest.mock('sources/cdeadmin_ui/security/ObjectGrantsSurface', () => ({__esModule: true, default: () => <div data-testid="grants" />}));

import ObjectPropertiesInspector, {isObjectPermissionsSupported} from 'sources/cdeadmin_ui/surfaces/ObjectPropertiesInspector';

const Inspector = withTheme(ObjectPropertiesInspector);
const NODE = {_type: 'table', _id: 5, server_id: 3, cde_engine_id: 'postgresql', label: 'orders'};
const RICH = {
  object_identity: {name: 'orders'}, comment: {text: 'All customer orders'},
  summary_attributes: [{key: 'owner', category: 'General', label: 'Owner', value: 'sales'}, {key: 'oid', category: 'System', label: 'OID', value: '16384', is_system: true},
    {key: 'note', category: 'General', label: 'Note', value: '', is_empty: true}],
  sections: [{id: 'columns', title: 'Columns', columns: ['name'], rows: [{name: 'id'}, {name: 'total'}]}],
  ddl: {available: true, source: 'catalog', sql: 'CREATE TABLE orders (id int);'},
  dependencies: [{name: 'customers'}], dependents: [],
};
const respond = (body, ok = true) => jest.fn().mockResolvedValue({ok, json: () => Promise.resolve(body)});

describe('ObjectPropertiesInspector', () => {
  const realFetch = global.fetch;
  afterEach(() => { global.fetch = realFetch; });

  it('reads the properties of the bound node and shows the comment, the attributes without the empty ones, the structure, the DDL and the dependencies', async () => {
    global.fetch = respond(RICH);
    render(<Inspector boundNodeData={NODE} instanceId="i1" />);
    await screen.findByText('All customer orders');
    const url = global.fetch.mock.calls[0][0];
    expect(url).toContain('/cdeadmin/api/object_dashboard/properties?');
    expect(url).toContain('node_type=table');
    expect(url).toContain('server_id=3');
    expect(screen.getByText('General · Owner')).toBeInTheDocument();
    expect(screen.getByText('System · OID')).toBeInTheDocument();
    expect(screen.queryByText('General · Note')).not.toBeInTheDocument();
    expect(screen.getByText('Columns (2)')).toBeInTheDocument();
    expect(screen.getByText('CREATE TABLE orders (id int);')).toBeInTheDocument();
    expect(screen.getByText('Dependencies (1)')).toBeInTheDocument();
    expect(screen.getByTestId('grants')).toBeInTheDocument();
  });

  it('falls back to the native panel alone when the host cannot be read, and hides sections the filter excludes', async () => {
    global.fetch = jest.fn().mockRejectedValue(new Error('offline'));
    render(<Inspector boundNodeData={NODE} renderNativeProperties={() => <div>Native registration</div>} />);
    expect(screen.getByText('Native registration')).toBeInTheDocument();
    await waitFor(() => expect(global.fetch).toHaveBeenCalled());
    expect(screen.queryByText('Comprehensive Object Attributes')).not.toBeInTheDocument();
  });

  it('shows only the DDL for the ddl filter', async () => {
    global.fetch = respond(RICH);
    render(<Inspector boundNodeData={NODE} sectionFilter="ddl" />);
    await screen.findByText('DDL / SQL Definition');
    expect(screen.queryByText('Comprehensive Object Attributes')).not.toBeInTheDocument();
    expect(screen.queryByTestId('grants')).not.toBeInTheDocument();
  });

  it('opens the customise dialog on the event and saves the choice to the host, telling the caller the new section filter', async () => {
    global.fetch = respond(RICH);
    const onSectionFilterChange = jest.fn();
    render(<Inspector boundNodeData={NODE} instanceId="i1" onSectionFilterChange={onSectionFilterChange} />);
    await screen.findByText('All customer orders');
    act(() => { window.dispatchEvent(new CustomEvent('scratchrobin:object-properties-customize', {detail: {instanceId: 'i1'}})); });
    await screen.findByText('Customize Object Properties View');
    fireEvent.click(screen.getByLabelText('Show Empty / Unset Attributes'));
    fireEvent.click(screen.getByRole('button', {name: 'Save Preferences'}));
    await waitFor(() => expect(global.fetch).toHaveBeenCalledWith('/cdeadmin/api/object_dashboard/preferences', expect.objectContaining({method: 'POST'})));
    const body = JSON.parse(global.fetch.mock.calls.find((c) => c[0].endsWith('/preferences'))[1].body);
    expect(body.properties.show_empty_attributes).toBe(true);
    expect(onSectionFilterChange).toHaveBeenCalledWith('all');
  });
});

describe('isObjectPermissionsSupported', () => {
  it('allows grantable kinds, and refuses engines without grants and non-grantable resource kinds', () => {
    expect(isObjectPermissionsSupported(NODE)).toBe(true);
    expect(isObjectPermissionsSupported({...NODE, cde_engine_id: 'sqlite'})).toBe(false);
    expect(isObjectPermissionsSupported({_type: 'cde_resource', cde_resource_kind: 'index', cde_engine_id: 'firebird'})).toBe(false);
    expect(isObjectPermissionsSupported({_type: 'column'})).toBe(false);
    expect(isObjectPermissionsSupported(null)).toBe(false);
  });
});
