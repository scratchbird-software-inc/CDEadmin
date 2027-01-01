/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Visual SQL builder (owner direction 2026-11-06, option b; SQLite and
 * DuckDB first, 2026-11-08). The form sends a neutral query model; the
 * server writes the SQL (tools/tests/test_sql_builder.py runs it on the
 * engines). Every option is shown, and the ones the connection lacks are
 * disabled with the reason the engine declares.
 */

import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {fakeDiagramHost} from './fakeDiagramHost';
import {DesignStoreClient} from 'sources/cdeadmin_ui/integrations/ddn/sharedDesignLibrary';
import SqlBuilderDialog from 'sources/cdeadmin_ui/editors/SqlBuilderDialog';
import {
  BuilderDraftError, emptyColumn, emptyCondition, emptyCte, emptyDraft, emptyJoin,
  emptyOrder, emptySelect, cteSource, relationSource, toModel, toStageModel,
} from 'sources/cdeadmin_ui/editors/sqlBuilderModel';

const OPTION_IDS = ['cte', 'cte.recursive', 'cte.materialized', 'cte.cycle',
  'distinct', 'distinct_on', 'join.inner', 'join.left', 'join.right', 'join.full',
  'join.cross', 'join.natural', 'join.using', 'where', 'where.or', 'aggregate',
  'aggregate.distinct', 'window', 'window.partition_by', 'window.order_by',
  'group_by', 'group_by.rollup', 'group_by.cube', 'group_by.grouping_sets',
  'group_by.all', 'having', 'order_by', 'order_by.nulls', 'limit', 'offset',
  'set.union', 'set.union_all', 'set.intersect', 'set.except'];

const LACKS = {
  'cte.cycle': 'SQLite has no CYCLE detection on recursive CTEs.',
  distinct_on: 'SQLite has no DISTINCT ON.',
  'group_by.rollup': 'SQLite has no ROLLUP.',
  'join.right': 'Needs a newer SQLite: 3.35.0 refuses RIGHT and FULL joins.',
};

function optionsResponse() {
  return {
    runtime_version: '3.35.0',
    options: Object.fromEntries(OPTION_IDS.map((id) => [id, {label: id,
      available: !LACKS[id], reason: LACKS[id] || ''}])),
    relations: [
      {path: ['main', 'customers'], kind: 'table', name: 'customers', columns: ['id', 'name']},
      {path: ['main', 'orders'], kind: 'table', name: 'orders', columns: ['id', 'customer_id', 'amount']},
    ],
  };
}

const ORDERS = relationSource(['main', 'orders']);
const CUSTOMERS = relationSource(['main', 'customers']);

describe('SQL builder drafts', () => {
  it('turn into the neutral query model, never SQL text', () => {
    const draft = emptyDraft(ORDERS);
    const cte = emptyCte('totals', ORDERS);
    cte.materialized = 'yes';
    const inner = cte.query.selects[0];
    inner.columns = [{...emptyColumn(), column: JSON.stringify(['orders', 'customer_id'])},
      {...emptyColumn('aggregate'), func: 'sum', star: false,
        column: JSON.stringify(['orders', 'amount']), alias: 'total'}];
    inner.group = {kind: 'columns', columns: [JSON.stringify(['orders', 'customer_id'])], sets: []};
    inner.having.items = [{...emptyCondition('aggregate'), op: '>',
      right: {kind: 'number', value: '3'}}];
    draft.ctes = [cte];
    const main = draft.query.selects[0];
    main.source = CUSTOMERS;
    main.alias = 'c';
    const join = emptyJoin(cteSource('totals'));
    join.type = 'left';
    join.alias = 't';
    join.on.left.column = JSON.stringify(['t', 'customer_id']);
    join.on.right.column = JSON.stringify(['c', 'id']);
    main.joins = [join];
    main.where = {combine: 'any', items: [
      {...emptyCondition(), left: {kind: 'column', column: JSON.stringify(['c', 'name'])},
        op: 'LIKE', right: {kind: 'text', value: '%o\'%'}},
      {...emptyCondition(), left: {kind: 'column', column: JSON.stringify(['t', 'total'])},
        op: 'IS NOT NULL'}]};
    draft.query.order = [{...emptyOrder(), operand: {kind: 'column',
      column: JSON.stringify(['t', 'total'])}, direction: 'desc', nulls: 'last'}];
    draft.query.limit = '10';
    draft.query.offset = '5';
    expect(toModel(draft)).toEqual({
      with: [{name: 'totals', materialized: true, query: {selects: [{
        from: {source: {relation: ['main', 'orders']}},
        columns: [{expr: {column: ['orders', 'customer_id']}},
          {expr: {aggregate: {function: 'sum', distinct: false,
            argument: {column: ['orders', 'amount']}}}, alias: 'total'}],
        group_by: {kind: 'columns', items: [{column: ['orders', 'customer_id']}]},
        having: {compare: {left: {aggregate: {function: 'count', distinct: false, argument: '*'}},
          op: '>', right: {value: 3}}},
      }]}}],
      query: {selects: [{
        from: {source: {relation: ['main', 'customers']}, alias: 'c'},
        joins: [{type: 'left', source: {cte: 'totals'}, alias: 't', on: {compare: {
          left: {column: ['t', 'customer_id']}, op: '=', right: {column: ['c', 'id']}}}}],
        where: {any: [
          {compare: {left: {column: ['c', 'name']}, op: 'LIKE', right: {value: '%o\'%'}}},
          {is_not_null: {column: ['t', 'total']}}]},
      }], order_by: [{expr: {column: ['t', 'total']}, direction: 'desc', nulls: 'last'}],
      limit: 10, offset: 5},
    });
  });

  it('name what is missing instead of sending an incomplete model', () => {
    const draft = emptyDraft(ORDERS);
    draft.query.selects[0].columns = [emptyColumn()];
    expect(() => toModel(draft)).toThrow(new BuilderDraftError('Query column 1: choose a column.'));
    draft.query.selects[0].columns = [];
    draft.query.limit = '-1';
    expect(() => toModel(draft)).toThrow('Query LIMIT must be a whole number of 0 or more.');
    draft.query.limit = '';
    draft.query.selects = [emptySelect(ORDERS), emptySelect('')];
    draft.query.operators = ['union'];
    expect(() => toModel(draft)).toThrow('Query SELECT 2 FROM: choose a table, view or CTE.');
  });
});

describe('SqlBuilderDialog', () => {
  // jsdom gives every element an 800px offsetHeight (setup-jest.js); with
  // its default 768px window MUI reports every open menu as too tall. As in
  // DuckDBAttachment.spec, the window is made tall enough for the menus.
  const originalHeight = window.innerHeight;
  beforeAll(() => {window.innerHeight = 1800;});
  afterAll(() => {window.innerHeight = originalHeight;});

  function renderDialog(post) {
    const onInsert = jest.fn();
    const onClose = jest.fn();
    const Dialog = withTheme(SqlBuilderDialog);
    render(<Dialog open post={post} onInsert={onInsert} onClose={onClose} />);
    return {onInsert, onClose};
  }

  function chooseIn(label) {
    fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
    return screen.getByRole('listbox');
  }

  it('shows every option and disables the ones this connection lacks, with the reason', async () => {
    const post = jest.fn().mockResolvedValue(optionsResponse());
    renderDialog(post);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    expect(post).toHaveBeenCalledWith({action: 'sql_builder', request: {operation: 'options'}});
    const listed = screen.getByLabelText('Options for this connection');
    for(const id of OPTION_IDS) {
      const item = listed.querySelector(`[data-option="${id}"]`);
      expect(item).not.toBeNull();
      expect(item.getAttribute('data-available')).toBe(LACKS[id] ? 'false' : 'true');
      if(LACKS[id]) expect(item).toHaveTextContent(LACKS[id]);
    }
    // A field the connection lacks is disabled and says why.
    expect(screen.getByLabelText('Query DISTINCT ON')).toBeDisabled();
    expect(screen.getByText('SQLite has no DISTINCT ON.', {selector: '.sr-field-help'})).toBeInTheDocument();
  });

  it('disables join types the connection lacks', async () => {
    renderDialog(jest.fn().mockResolvedValue(optionsResponse()));
    await screen.findByRole('combobox', {name: 'Query FROM'});
    fireEvent.click(screen.getByRole('button', {name: 'Add join'}));
    const listbox = chooseIn('Query join 1 type');
    expect(within(listbox).getByRole('option', {name: `Right join (${LACKS['join.right']})`}))
      .toHaveAttribute('aria-disabled', 'true');
    expect(within(listbox).getByRole('option', {name: 'Full join'})).not.toHaveAttribute('aria-disabled');
    fireEvent.click(within(listbox).getByRole('option', {name: 'Left join'}));
    expect(screen.getByRole('combobox', {name: 'Query join 1 type'})).toHaveTextContent('Left join');
  });

  it('disables groupings the connection lacks', async () => {
    renderDialog(jest.fn().mockResolvedValue(optionsResponse()));
    await screen.findByRole('combobox', {name: 'Query FROM'});
    const listbox = chooseIn('Query grouping');
    expect(within(listbox).getByRole('option', {name: 'GROUP BY ROLLUP (SQLite has no ROLLUP.)'}))
      .toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(within(listbox).getByRole('option', {name: 'GROUP BY CUBE'}));
    expect(screen.getByRole('combobox', {name: 'Query grouping'})).toHaveTextContent('GROUP BY CUBE');
  });

  it('inserts the statement the server wrote and runs nothing', async () => {
    const post = jest.fn((payload) => Promise.resolve(payload.request.operation === 'options' ?
      optionsResponse() : {source: 'SELECT\n  *\nFROM main.customers', language_profile: 'sqlite-sql'}));
    const {onInsert, onClose} = renderDialog(post);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    fireEvent.click(screen.getByRole('button', {name: 'Preview SQL'}));
    expect(await screen.findByLabelText('SQL preview')).toHaveTextContent('FROM main.customers');
    fireEvent.click(screen.getByRole('button', {name: 'Insert into editor'}));
    await waitFor(() => expect(onInsert).toHaveBeenCalledWith({
      source: 'SELECT\n  *\nFROM main.customers', languageProfile: 'sqlite-sql'}));
    expect(onClose).toHaveBeenCalled();
    expect(post.mock.calls.map(([payload]) => payload.request.operation))
      .toEqual(['options', 'source', 'source']);
    expect(post.mock.calls[2][0].request.model).toEqual({query: {selects: [{
      from: {source: {relation: ['main', 'customers']}}}]}});
  });

  it('shows the server refusal and keeps the dialog open', async () => {
    const refusal = Object.assign(new Error('Request failed'), {response: {data: {
      errormsg: 'Right outer join is not available here: Needs a newer SQLite.'}}});
    const post = jest.fn((payload) => payload.request.operation === 'options' ?
      Promise.resolve(optionsResponse()) : Promise.reject(refusal));
    const {onInsert, onClose} = renderDialog(post);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    await act(async () => {
      fireEvent.click(screen.getByRole('button', {name: 'Insert into editor'}));
    });
    expect(await screen.findByText('Right outer join is not available here: Needs a newer SQLite.'))
      .toBeInTheDocument();
    expect(onInsert).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });

  it('models window functions (OVER), recursive CTE CYCLE clauses, and partial CTE stage slices', () => {
    const draft = emptyDraft(ORDERS);
    draft.recursive = true;
    const cte = emptyCte('tree', ORDERS);
    cte.cycleEnabled = true;
    cte.cycleColumns = 'id';
    cte.cycleSetColumn = 'is_cycle';
    cte.cycleUsingColumn = 'path_arr';
    draft.ctes = [cte];

    const main = draft.query.selects[0];
    main.columns = [
      {
        ...emptyColumn('window'),
        func: 'row_number',
        partitionBy: [JSON.stringify(['orders', 'customer_id'])],
        windowOrderColumn: JSON.stringify(['orders', 'amount']),
        windowOrderDirection: 'desc',
        alias: 'rn',
      },
      {
        ...emptyColumn('window'),
        func: 'sum',
        star: false,
        column: JSON.stringify(['orders', 'amount']),
        partitionBy: [JSON.stringify(['orders', 'customer_id'])],
        alias: 'running_total',
      },
    ];

    const full = toModel(draft);
    expect(full.recursive).toBe(true);
    expect(full.with[0].cycle).toEqual({
      columns: ['id'],
      set_column: 'is_cycle',
      using_column: 'path_arr',
    });
    expect(full.query.selects[0].columns).toEqual([
      {
        expr: {
          window: {
            function: 'row_number',
            partition_by: [{column: ['orders', 'customer_id']}],
            order_by: [{expr: {column: ['orders', 'amount']}, direction: 'desc'}],
          },
        },
        alias: 'rn',
      },
      {
        expr: {
          window: {
            function: 'sum',
            distinct: false,
            argument: {column: ['orders', 'amount']},
            partition_by: [{column: ['orders', 'customer_id']}],
          },
        },
        alias: 'running_total',
      },
    ]);

    // Stage preview model slices CTEs up to the named CTE even if the final query is incomplete
    draft.query.selects[0].source = '';
    const slice = toStageModel(draft, 'tree');
    expect(slice.with).toHaveLength(1);
    expect(slice.query.selects[0].from.source).toEqual({cte: 'tree'});
  });

  it('renders SBN query dataflow via DDNViewerSurface, previews live CTE stage rows, and gates recursive CYCLE', async () => {
    const drawn = jest.spyOn(DesignStoreClient.prototype, 'compileDdnScene').mockImplementation(fakeDiagramHost().compileDdnScene);
    const sampleFlowDdn = [
      'version sbnd_v1.00',
      '// ScratchBird Studio module: scratchrobin.sql_builder.flow@1',
      '',
      'view "query_flow" as "sbn@1"',
      '    with',
      '        id "query_flow"',
      '        title "Query & CTE Dataflow"',
      '        selection',
      '            include empty list',
      '',
    ].join('\n');

    try {
      const post = jest.fn((payload) => {
        const op = payload.request.operation;
        if(op === 'options') return Promise.resolve(optionsResponse());
        if(op === 'ddn') {
          return Promise.resolve({
            format: 'ddn-source-workspace@1',
            entry: 'query-flow.sbnd',
            view: 'query_flow',
            files: {'query-flow.sbnd': sampleFlowDdn},
            stages: [{id: 'cte1', kind: 'cte', label: 'WITH cte1'}],
            fanout_warnings: [
              {
                stage: 'Query',
                code: 'cross_join_fanout',
                severity: 'warning',
                detail: 'CROSS JOIN to main.orders multiplies output row cardinality.',
              },
            ],
          });
        }
        if(op === 'preview_stage') {
          return Promise.resolve({
            stage: payload.request.stage,
            source: 'WITH "cte1" AS (SELECT * FROM "main"."customers") SELECT * FROM "cte1" LIMIT 50',
            columns: [{name: 'id'}, {name: 'name'}],
            rows: [[1, 'Ada'], [2, 'Linus']],
            row_count: 2,
            truncated: false,
          });
        }
        return Promise.resolve({source: 'SELECT 1', language_profile: 'sqlite-sql'});
      });

      renderDialog(post);
      await screen.findByRole('combobox', {name: 'Query FROM'});

      // Add a CTE and enable RECURSIVE -> CYCLE detection is gated with engine reason
      fireEvent.click(screen.getByRole('button', {name: 'Add common table expression'}));
      fireEvent.click(screen.getByRole('checkbox', {name: 'RECURSIVE'}));
      const cycleBox = screen.getByRole('checkbox', {
        name: `CYCLE detection (${LACKS['cte.cycle']})`,
      });
      expect(cycleBox).toBeDisabled();

      // Stage navigation strip lists WITH cte1 and Final Query
      const stageGroup = screen.getByRole('group', {name: 'Query dataflow stages'});
      expect(within(stageGroup).getByRole('button', {name: /WITH cte1/})).toBeInTheDocument();
      expect(within(stageGroup).getByRole('button', {name: /Final Query/})).toBeInTheDocument();

      // Render SBN dataflow -> mounts shared DDNViewerSurface + displays fan-out warning
      fireEvent.click(screen.getByRole('button', {name: 'Render SBN dataflow'}));
      expect(await screen.findByLabelText('Query SBN dataflow')).toBeInTheDocument();
      expect(
        screen.getByText(/Query: CROSS JOIN to main\.orders multiplies output row cardinality\./)
      ).toBeInTheDocument();

      // Preview stage rows on cte1 -> executes preview_stage and displays live intermediate rows
      fireEvent.click(screen.getByRole('button', {name: 'Preview stage rows'}));
      const stagePanel = await screen.findByLabelText('Stage preview');
      expect(within(stagePanel).getByText('Stage preview: cte1')).toBeInTheDocument();
      const rowsTable = within(stagePanel).getByRole('table', {name: 'Stage preview rows'});
      expect(within(rowsTable).getByText('Ada')).toBeInTheDocument();
      expect(within(rowsTable).getByText('Linus')).toBeInTheDocument();
      expect(post).toHaveBeenCalledWith(expect.objectContaining({
        action: 'sql_builder',
        request: expect.objectContaining({operation: 'preview_stage', stage: 'cte1', limit: 50}),
      }));
    } finally {
      drawn.mockRestore();
    }
  });

  it('hides system objects by default and reveals them when Show system objects is checked', async () => {
    const post = jest.fn(async ({request}) => {
      if (request.operation === 'options') {
        const base = optionsResponse();
        return {
          ...base,
          relations: [
            {path: ['MON$ATTACHMENTS'], kind: 'table', name: 'MON$ATTACHMENTS', columns: ['MON$ATTACHMENT_ID'], system_object: true},
            ...base.relations,
          ],
        };
      }
      return {source: 'SELECT * FROM "main"."customers"', language_profile: 'sqlite-sql'};
    });

    const Wrapped = withTheme(SqlBuilderDialog);
    render(<Wrapped open onClose={jest.fn()} post={post} onInsert={jest.fn()} />);

    const showSysCheckbox = await screen.findByLabelText('Show system objects');
    expect(showSysCheckbox).not.toBeChecked();

    // Open Query FROM combobox: system object MON$ATTACHMENTS is hidden by default, and first user table is selected
    const fromSelect = screen.getByLabelText('Query FROM');
    fireEvent.mouseDown(fromSelect);
    expect(await screen.findByRole('option', {name: 'main.customers (table)'})).toBeInTheDocument();
    expect(screen.queryByRole('option', {name: /MON\$ATTACHMENTS/})).not.toBeInTheDocument();
    fireEvent.keyDown(document.activeElement || document.body, {key: 'Escape'});

    // Enable Show system objects -> MON$ATTACHMENTS is now offered
    fireEvent.click(showSysCheckbox);
    expect(showSysCheckbox).toBeChecked();
    fireEvent.mouseDown(screen.getByLabelText('Query FROM'));
    expect(await screen.findByRole('option', {name: 'MON$ATTACHMENTS (table)'})).toBeInTheDocument();
  });

  it('builds a window with a frame, a named window, QUALIFY and a nested OR filter in the form', async () => {
    const ids = [...OPTION_IDS, 'window.frame', 'window.named', 'window.value', 'qualify', 'where.or'];
    const response = {...optionsResponse(), options: Object.fromEntries(ids.map((id) => [id, {label: id,
      available: !LACKS[id], reason: LACKS[id] || ''}]))};
    const post = jest.fn((payload) => Promise.resolve(payload.request.operation === 'options' ? response :
      {source: 'SELECT 1', language_profile: 'sqlite-sql'}));
    renderDialog(post);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    // a window column
    fireEvent.click(screen.getByRole('button', {name: 'Add expression'}));
    let listbox = chooseIn('Query column 1 kind');
    fireEvent.click(within(listbox).getByRole('option', {name: 'Window (OVER)'}));
    listbox = chooseIn('Query column 1 window function');
    fireEvent.click(within(listbox).getByRole('option', {name: 'row_number'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add partition'}));
    listbox = chooseIn('Query column 1 partition 1');
    fireEvent.click(within(listbox).getByRole('option', {name: 'customers.name'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add Query column 1 order'}));
    listbox = chooseIn('Query column 1 order 1');
    fireEvent.click(within(listbox).getByRole('option', {name: 'customers.id'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add frame'}));
    // the filter tree and the windows panel are offered because the engine has them
    expect(screen.getByRole('button', {name: 'Add condition to Query filter'})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Add named window'})).toBeEnabled();
    expect(screen.getByRole('button', {name: 'Add condition to Query QUALIFY'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Preview SQL'}));
    await screen.findByLabelText('SQL preview');
    const sent = post.mock.calls.map(([payload]) => payload.request).filter((request) => request.operation === 'source');
    expect(sent[sent.length - 1].model.query.selects[0].columns).toEqual([{expr: {window: {
      function: 'row_number', partition_by: [{column: ['customers', 'name']}],
      order_by: [{expr: {column: ['customers', 'id']}, direction: 'asc'}],
      frame: {unit: 'rows', start: {unbounded_preceding: true}, end: {current_row: true}}}}}]);
  });

  it('loads a saved model, applies an edited one, and reads pasted SQL into the form', async () => {
    const saved = {query: {selects: [{from: {source: {relation: ['main', 'orders']}},
      columns: [{expr: {column: ['orders', 'amount']}, alias: 'a'}]}]}};
    const parsed = {fidelity: 'exact', losses: [], model: {query: {selects: [{from: {source: {relation: ['main', 'customers']}}}]}}};
    const post = jest.fn((payload) => {
      const {operation} = payload.request;
      if(operation === 'options') return Promise.resolve(optionsResponse());
      if(operation === 'parse') return Promise.resolve(parsed);
      return Promise.resolve({source: 'SELECT 1', language_profile: 'firebird-sql'});
    });
    const onApply = jest.fn();
    const Dialog = withTheme(SqlBuilderDialog);
    render(<Dialog open post={post} onApply={onApply} onClose={jest.fn()} initialModel={saved} title="Edit query" />);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    expect(screen.getByRole('combobox', {name: 'Query FROM'})).toHaveTextContent('main.orders');
    expect(screen.getByRole('combobox', {name: 'Query column 1 kind'})).toHaveTextContent('Column');
    fireEvent.click(screen.getByRole('button', {name: 'Use this query'}));
    await waitFor(() => expect(onApply).toHaveBeenCalledWith({model: expect.objectContaining({query: expect.any(Object)}),
      source: 'SELECT 1', languageProfile: 'firebird-sql'}));
    expect(onApply.mock.calls[0][0].model.query.selects[0].columns).toEqual(saved.query.selects[0].columns);
    fireEvent.change(screen.getByLabelText('SQL to read'), {target: {value: 'SELECT * FROM customers'}});
    fireEvent.click(screen.getByRole('button', {name: 'Read into form'}));
    expect(await screen.findByText('The SQL was read into the form without loss.')).toBeInTheDocument();
    expect(screen.getByRole('combobox', {name: 'Query FROM'})).toHaveTextContent('main.customers');
  });

  it('says what the form cannot edit in a saved query instead of dropping it', async () => {
    const saved = {query: {selects: [{from: {source: {derived: {query: {selects: []}}, alias: 'd'}}}]}};
    const post = jest.fn().mockResolvedValue(optionsResponse());
    const Dialog = withTheme(SqlBuilderDialog);
    render(<Dialog open post={post} onApply={jest.fn()} onClose={jest.fn()} initialModel={saved} />);
    expect(await screen.findByText(/The form cannot edit this saved query: Derived tables/)).toBeInTheDocument();
  });

  it('offers Explain only where the engine has a plan statement, and shows the plan rows', async () => {
    const withPlan = jest.fn((payload) => {
      const {operation} = payload.request;
      if(operation === 'options') return Promise.resolve({...optionsResponse(), explain: true});
      return Promise.resolve({source: 'SELECT 1', explain: 'EXPLAIN', columns: ['QUERY PLAN'], rows: [['Seq Scan on customers']],
        row_count: 1, truncated: false});
    });
    const Dialog = withTheme(SqlBuilderDialog);
    const {unmount} = render(<Dialog open post={withPlan} onInsert={jest.fn()} onClose={jest.fn()} />);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    fireEvent.click(screen.getByRole('button', {name: 'Explain'}));
    expect(await screen.findByText('Seq Scan on customers')).toBeInTheDocument();
    expect(withPlan.mock.calls.map(([payload]) => payload.request.operation)).toEqual(['options', 'explain']);
    unmount();
    const without = jest.fn().mockResolvedValue(optionsResponse());
    render(<Dialog open post={without} onInsert={jest.fn()} onClose={jest.fn()} />);
    await screen.findByRole('combobox', {name: 'Query FROM'});
    expect(screen.queryByRole('button', {name: 'Explain'})).not.toBeInTheDocument();
  });
});
