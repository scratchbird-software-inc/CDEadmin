/*
 * The cube designer's forms for calculated measures, KPIs, hierarchies and many-to-many bridges (docs/CUBES.md CB-MOD-06, 08, 09, 11): the model functions say what is wrong in words and return the next
 * model; the dialogs list, edit and remove with typed controls and hand the next model to the designer's save. The host validates (tools/tests/test_cube_designer_forms.py).
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {BridgesDialog, CalculatedMeasuresDialog, HierarchiesDialog, KpiDialog} from 'sources/cdeadmin_ui/integrations/ddn/CubeAdvancedDialogs';
import * as m from 'sources/cdeadmin_ui/integrations/ddn/cubeAdvancedModel';

const model = () => ({
  sources: [{id: 'sales'}, {id: 'tags'}],
  measures: [{id: 'revenue', name: 'Revenue', aggregation: 'sum', field: {source_id: 'sales', field: 'amount'}}, {id: 'cost', name: 'Cost', aggregation: 'sum', field: {source_id: 'sales', field: 'cost'}},
    {id: 'margin', name: 'Margin', aggregation: 'none', field: null, expression: {operator: 'subtract', left: {measure: 'revenue'}, right: {measure: 'cost'}}}],
  dimensions: [{id: 'region', name: 'Region', field: {source_id: 'sales', field: 'region'}, hierarchies: [{id: 'geo', name: 'Geography', hierarchy_kind: 'level', levels: [
    {id: 'geo_country', name: 'Country', field: {source_id: 'sales', field: 'country'}, relationship_type: 'fixed'}]}]}],
  measure_groups: [{id: 'g1', name: 'Sales', fact_source: 'sales', measures: ['revenue'], dimension_usage: [{dimension_id: 'region', relationship_kind: 'regular', active: true}]}],
  perspectives: [{id: 'p1', name: 'Finance', measures: ['margin'], hierarchies: ['geo']}], kpis: [],
});

describe('calculated measures', () => {
  it('reads a chain, writes one, and refuses what the host would refuse, in words', () => {
    const chain = m.expressionToChain(model().measures[2].expression);
    expect(chain).toEqual({terms: [{kind: 'measure', value: 'revenue'}, {kind: 'measure', value: 'cost'}], operators: ['subtract']});
    expect(m.expressionToChain({operator: 'add', left: {measure: 'a'}, right: {operator: 'add', left: {measure: 'b'}, right: {measure: 'c'}}})).toBeNull();
    expect(m.expressionText(model().measures[2].expression, {revenue: 'Revenue', cost: 'Cost'})).toBe('Revenue − Cost');
    const draft = {...m.emptyCalculated(), name: 'Margin pct', terms: [{kind: 'measure', value: 'margin'}, {kind: 'literal', value: '100'}, {kind: 'measure', value: 'revenue'}], operators: ['multiply', 'divide']};
    const out = m.saveCalculated(model(), draft);
    expect(out.error).toBeUndefined();
    expect(out.model.measures.at(-1)).toMatchObject({id: 'margin_pct', aggregation: 'none', field: null, expression: {operator: 'divide', left: {operator: 'multiply'}, right: {measure: 'revenue'}}});
    expect(m.saveCalculated(model(), {...draft, name: ''}).error).toMatch(/needs a name/);
    expect(m.saveCalculated(model(), {...draft, terms: [draft.terms[0]]}).error).toMatch(/at least two terms/);
    expect(m.saveCalculated(model(), {...draft, terms: [{kind: 'measure', value: ''}, draft.terms[1], draft.terms[2]]}).error).toMatch(/Choose the measure for term 1/);
    expect(m.saveCalculated(model(), {...draft, terms: [draft.terms[0], {kind: 'literal', value: 'x'}, draft.terms[2]]}).error).toMatch(/must be a number/);
    expect(m.saveCalculated(model(), {...draft, name: 'Cost'}).error).toMatch(/already exists/);
    expect(m.saveCalculated(model(), {...draft, existing: 'margin', id: 'margin', name: 'Margin', terms: [{kind: 'measure', value: 'margin'}, draft.terms[1]], operators: ['add']}).error).toMatch(/cannot use itself/);
  });
  it('refuses to remove a measure something uses', () => {
    expect(m.removeMeasure(model(), 'margin').error).toMatch(/perspective Finance/);
    expect(m.removeMeasure({...model(), perspectives: []}, 'margin').model.measures.map((x) => x.id)).toEqual(['revenue', 'cost']);
    expect(m.usedBy({...model(), perspectives: []}, 'revenue')).toEqual(['measure Margin']);
  });
  it('lists, edits in place and removes in the dialog', async () => {
    const onSave = jest.fn().mockResolvedValue(true);
    const Dialog = withTheme(CalculatedMeasuresDialog);
    render(<Dialog open model={{...model(), perspectives: []}} onSave={onSave} onClose={() => {}} />);
    expect(await screen.findByLabelText('Existing calculated measures')).toHaveTextContent('Margin = Revenue − Cost');
    fireEvent.click(screen.getByRole('button', {name: 'Edit Margin'}));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Gross margin'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save calculated measure'}));
    await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({measures: expect.arrayContaining([expect.objectContaining({id: 'margin', name: 'Gross margin'})])}), 'Saved calculated measure Gross margin'));
    fireEvent.click(await screen.findByRole('button', {name: 'Remove Margin'}));
    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(2));
  });
  it('shows the refusal for a measure that is in use and does not save', async () => {
    const onSave = jest.fn();
    const Dialog = withTheme(CalculatedMeasuresDialog);
    render(<Dialog open model={model()} onSave={onSave} onClose={() => {}} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Remove Margin'}));
    expect(await screen.findByText(/It is used by perspective Finance/)).toBeInTheDocument();
    expect(onSave).not.toHaveBeenCalled();
  });
});

describe('KPIs', () => {
  const draft = () => ({...m.emptyKpi(), name: 'Revenue health', valueMeasure: 'revenue', targetKind: 'measure', targetMeasure: 'cost'});
  it('builds a KPI and refuses what the evaluator would, in words', () => {
    const out = m.saveKpi(model(), {...draft(), trendOn: true});
    expect(out.model.kpis[0]).toEqual({id: 'revenue_health', name: 'Revenue health', description: '', value_measure: 'revenue', target: {kind: 'measure', measure: 'cost'}, direction: 'higher_is_better',
      status: {good: 1, warning: 0.9}, trend: {tolerance: 0.02}, unit: null});
    expect(m.kpiToDraft(out.model.kpis[0])).toMatchObject({existing: 'revenue_health', targetKind: 'measure', good: '1', trendOn: true});
    expect(m.saveKpi(model(), {...draft(), valueMeasure: ''}).error).toMatch(/measure the KPI reports/);
    expect(m.saveKpi(model(), {...draft(), targetMeasure: 'revenue'}).error).toMatch(/must differ/);
    expect(m.saveKpi(model(), {...draft(), targetKind: 'constant', targetValue: '0'}).error).toMatch(/other than zero/);
    expect(m.saveKpi(model(), {...draft(), warning: '1.5'}).error).toMatch(/bad side/);
    expect(m.saveKpi(model(), {...draft(), direction: 'lower_is_better', good: '1', warning: '0.5'}).error).toMatch(/bad side/);
    expect(m.saveKpi(model(), {...draft(), good: 'x'}).error).toMatch(/as numbers/);
    expect(m.saveKpi(model(), {...draft(), trendOn: true, tolerance: '2'}).error).toMatch(/fraction/);
    expect(m.saveKpi(out.model, draft()).error).toMatch(/already exists/);
    expect(m.removeKpi(out.model, 'revenue_health').kpis).toEqual([]);
  });
  it('is made in the dialog with typed controls and needs a measure first', async () => {
    const onSave = jest.fn().mockResolvedValue(true);
    const Dialog = withTheme(KpiDialog);
    const {rerender} = render(<Dialog open model={{...model(), measures: []}} onSave={onSave} onClose={() => {}} />);
    expect(await screen.findByRole('button', {name: 'New KPI'})).toBeDisabled();
    rerender(<Dialog open model={model()} onSave={onSave} onClose={() => {}} />);
    fireEvent.click(screen.getByRole('button', {name: 'New KPI'}));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Cost control'}});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Measure it reports'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Cost'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Target measure'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Revenue'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save KPI'}));
    await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({kpis: [expect.objectContaining({id: 'cost_control', value_measure: 'cost', target: {kind: 'measure', measure: 'revenue'}})]}), 'Saved KPI Cost control'));
  });
});

describe('hierarchies', () => {
  const dim = () => model().dimensions[0];
  it('adds a level hierarchy and a parent-child hierarchy to a dimension that already has one', () => {
    const levels = {...m.emptyHierarchy(dim()), name: 'Sales areas', levels: [{name: 'Region', column: 'region', relationshipType: 'changing'}, {name: 'City', column: 'city', relationshipType: 'changing'}, {name: '', column: '', relationshipType: 'changing'}]};
    const one = m.saveHierarchy(model(), levels).model;
    const added = one.dimensions[0].hierarchies;
    expect(added.map((h) => h.id)).toEqual(['geo', 'region_sales_areas']);
    expect(added[1].levels.map((l) => [l.name, l.field.field])).toEqual([['Region', 'region'], ['City', 'city']]);       // an empty level row is not a level
    const pc = {...m.emptyHierarchy(dim()), name: 'Org', kind: 'parent_child', childColumn: 'id', parentColumn: 'boss', maxDepth: '6', ragged: true};
    expect(m.saveHierarchy(one, pc).model.dimensions[0].hierarchies[2]).toMatchObject({hierarchy_kind: 'parent_child', max_depth: 6, ragged: true, child_field: {field: 'id'}, parent_field: {field: 'boss'}});
    expect(m.saveHierarchy(model(), {...levels, name: ''}).error).toMatch(/needs a name/);
    expect(m.saveHierarchy(model(), {...levels, levels: [{name: '', column: ''}]}).error).toMatch(/at least one level/);
    expect(m.saveHierarchy(model(), {...pc, parentColumn: ''}).error).toMatch(/child key and the parent key/);
    expect(m.saveHierarchy(model(), {...pc, parentColumn: 'id'}).error).toMatch(/must differ/);
    expect(m.saveHierarchy(model(), {...pc, maxDepth: '0'}).error).toMatch(/whole number from 1 to 64/);
    expect(m.saveHierarchy(model(), {...levels, dimensionId: 'ghost'}).error).toMatch(/Choose the dimension/);
  });
  it('reorders levels, edits in place and keeps at least one hierarchy and any that a perspective uses', () => {
    expect(m.moveLevel([1, 2, 3], 0, 1)).toEqual([2, 1, 3]);
    expect(m.moveLevel([1, 2, 3], 0, -1)).toEqual([1, 2, 3]);
    expect(m.removeHierarchy(model(), 'region', 'geo').error).toMatch(/at least one hierarchy/);
    const two = m.saveHierarchy(model(), {...m.emptyHierarchy(dim()), name: 'Other', levels: [{name: 'Z', column: 'z', relationshipType: 'fixed'}]}).model;
    expect(m.removeHierarchy(two, 'region', 'geo').error).toMatch(/used by perspective Finance/);
    expect(m.removeHierarchy(two, 'region', 'region_other').model.dimensions[0].hierarchies.map((h) => h.id)).toEqual(['geo']);
    const back = m.hierarchyToDraft('region', two.dimensions[0].hierarchies[0]);
    expect(m.saveHierarchy(two, {...back, name: 'Geography renamed'}).model.dimensions[0].hierarchies[0]).toMatchObject({id: 'geo', name: 'Geography renamed'});
  });
  it('lists them in the dialog and moves a level with the controls', async () => {
    const onSave = jest.fn().mockResolvedValue(true);
    const Dialog = withTheme(HierarchiesDialog);
    render(<Dialog open model={model()} onSave={onSave} onClose={() => {}} />);
    expect(await screen.findByLabelText('Existing hierarchies')).toHaveTextContent('Geography (Region, 1 levels)');
    fireEvent.click(screen.getByRole('button', {name: 'New hierarchy'}));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Areas'}});
    fireEvent.change(screen.getByLabelText('Level 1 name'), {target: {value: 'Region'}});
    fireEvent.change(screen.getByLabelText('Level 1 column'), {target: {value: 'region'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add a level'}));
    fireEvent.change(screen.getByLabelText('Level 2 name'), {target: {value: 'City'}});
    fireEvent.change(screen.getByLabelText('Level 2 column'), {target: {value: 'city'}});
    fireEvent.click(screen.getByRole('button', {name: 'Move level 2 up'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save hierarchy'}));
    await waitFor(() => expect(onSave).toHaveBeenCalled());
    expect(onSave.mock.calls[0][0].dimensions[0].hierarchies[1].levels.map((l) => l.name)).toEqual(['City', 'Region']);
  });
});

describe('many-to-many bridges', () => {
  const draft = () => ({...m.emptyBridge(model()), groupId: 'g1', dimensionId: 'region', sourceId: 'tags', factKey: 'order_id', dimensionKey: 'region_id'});
  it('sets a bridge and an allocation on a usage, refuses incomplete ones and turns it back into an ordinary relationship', () => {
    const out = m.saveBridge(model(), draft()).model;
    expect(out.measure_groups[0].dimension_usage[0]).toMatchObject({relationship_kind: 'many_to_many', bridge: {source_id: 'tags', fact_key: {source_id: 'tags', field: 'order_id'}, allocation: 'flag_double_count'}});
    expect(m.listUsages(out)[0].usage.bridge.allocation).toBe('flag_double_count');
    expect(m.bridgeToDraft(m.listUsages(out)[0])).toMatchObject({sourceId: 'tags', factKey: 'order_id', dimensionKey: 'region_id'});
    expect(m.saveBridge(model(), {...draft(), groupId: ''}).error).toMatch(/Choose a measure group/);
    expect(m.saveBridge(model(), {...draft(), sourceId: 'ghost'}).error).toMatch(/bridge table/);
    expect(m.saveBridge(model(), {...draft(), factKey: ''}).error).toMatch(/fact key/);
    expect(m.saveBridge(model(), {...draft(), allocation: 'weighted_by_measure'}).error).toMatch(/needs the bridge column that holds the weight/);
    expect(m.saveBridge(model(), {...draft(), allocation: 'weighted_by_measure', weightField: 'weight'}).model.measure_groups[0].dimension_usage[0].bridge.weight_field.field).toBe('weight');
    const back = m.removeBridge(out, 'g1', 'region').measure_groups[0].dimension_usage[0];
    expect(back).toMatchObject({relationship_kind: 'regular'});
    expect(back.bridge).toBeUndefined();
  });
  it('is made in the dialog, says what the compiler does not do yet, and is never blank', async () => {
    const onSave = jest.fn().mockResolvedValue(true);
    const Dialog = withTheme(BridgesDialog);
    const {rerender} = render(<Dialog open model={{...model(), measure_groups: []}} onSave={onSave} onClose={() => {}} />);
    expect(await screen.findByRole('button', {name: 'New bridge'})).toBeDisabled();
    expect(screen.getByText(/Set up the usage of a dimension/)).toBeInTheDocument();
    rerender(<Dialog open model={model()} onSave={onSave} onClose={() => {}} />);
    expect(screen.getByText(/splitting equally or by weight is stored but a query that needs it is refused/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'New bridge'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Measure group'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Sales'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Dimension'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'region'}));
    fireEvent.change(screen.getByLabelText('Column with the fact key'), {target: {value: 'order_id'}});
    fireEvent.change(screen.getByLabelText('Column with the dimension key'), {target: {value: 'region_id'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save bridge'}));
    await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({measure_groups: [expect.objectContaining({dimension_usage: [expect.objectContaining({relationship_kind: 'many_to_many'})]})]}), 'Saved bridge for region'));
  });
});
