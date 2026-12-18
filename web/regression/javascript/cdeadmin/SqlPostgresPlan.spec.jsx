/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {fireEvent, render, screen, within} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import SqlPlanGraph from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlPlanGraph';
import {parsePostgresPlan, slowestNodes} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/sqlPostgresPlan';
import {SqlPostgresAnalyzeConsentDialog} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlPostgresDiagnostics';

const Graph = withTheme(SqlPlanGraph);
const Dialog = withTheme(SqlPostgresAnalyzeConsentDialog);

const PLAN = JSON.stringify([{
  Plan: {
    'Node Type': 'Hash Join', 'Total Cost': 40.5, 'Plan Rows': 10, 'Actual Total Time': 12.0, 'Actual Loops': 1,
    Plans: [
      {'Node Type': 'Seq Scan', 'Relation Name': 'orders', Schema: 'public', Alias: 'o', 'Actual Total Time': 3.0, 'Actual Loops': 2},
      {'Node Type': 'Index Scan', 'Index Name': 'customers_pkey', 'Relation Name': 'customers', Alias: 'c',
        'Actual Total Time': 1.5, 'Actual Loops': 1},
    ],
  },
  'Planning Time': 0.2, 'Execution Time': 12.4,
}]);

describe('PostgreSQL plan graph', () => {
  it('turns EXPLAIN (FORMAT JSON) into the shared graph with labels, totals and exclusive time', () => {
    const graph = parsePostgresPlan(PLAN);
    expect(graph).toMatchObject({available: true, format: 'JSON', roots: [0], hasActual: true});
    expect(graph.nodes.map((n) => n.label)).toEqual([
      'Hash Join', 'Seq Scan on public.orders o', 'Index Scan using customers_pkey on customers c']);
    expect(graph.nodes[0].children).toEqual([1, 2]);
    expect(graph.metadata).toEqual([{name: 'Planning Time', value: '0.2'}, {name: 'Execution Time', value: '12.4'}]);
    const exclusive = (i) => graph.nodes[i].facts.find((f) => f.name.startsWith('Exclusive')).value;
    // 12 - (3*2 + 1.5) = 4.5; the scan ran twice, so its own time counts both loops
    expect(exclusive(0)).toBe('4.5');
    expect(exclusive(1)).toBe('6');
    expect(slowestNodes(graph, 2).map((t) => t.node.id)).toEqual([1, 0]);
  });

  it('shows plans that were not run as estimates and refuses text, other JSON and oversized plans', () => {
    const estimate = parsePostgresPlan(JSON.stringify([{Plan: {'Node Type': 'Result', 'Total Cost': 0.01}}]));
    expect(estimate).toMatchObject({available: true, hasActual: false});
    expect(slowestNodes(estimate)).toEqual([]);
    expect(parsePostgresPlan('Seq Scan on t  (cost=0.00..1.00)').available).toBe(false);
    expect(parsePostgresPlan('{"a": 1}').available).toBe(false);
    expect(parsePostgresPlan('').available).toBe(false);
    let deep = {'Node Type': 'Leaf'};
    for (let i = 0; i < 80; i++) deep = {'Node Type': 'N', Plans: [deep]};
    const refused = parsePostgresPlan(JSON.stringify([{Plan: deep}]));
    expect(refused.available).toBe(false);
    expect(refused.reason).toMatch(/limit/);
  });

  it('renders the tree, totals and slowest operators, and selects an operator\'s facts', () => {
    render(<Graph graph={parsePostgresPlan(PLAN)} />);
    const tree = screen.getByRole('tree', {name: 'Operator graph'});
    expect(within(tree).getAllByRole('treeitem')).toHaveLength(3);
    expect(screen.getByText(/Execution Time:/).parentElement).toHaveTextContent('12.4');
    const slow = screen.getByLabelText('Slowest operators');
    fireEvent.click(within(slow).getByText('Index Scan using customers_pkey on customers c').closest('li') ?
      within(slow).getAllByRole('button')[1] : within(slow).getAllByRole('button')[0]);
    expect(screen.getByLabelText('Selected native operator')).toBeInTheDocument();
  });

  it('renders nothing when there is no graph', () => {
    const {container} = render(<Graph graph={parsePostgresPlan('plain text')} />);
    expect(container.querySelector('[data-cdeadmin-qa-key="sql-surface.plan-graph"]')).toBeNull();
  });
});

describe('PostgreSQL Explain options dialog', () => {
  it('sends the new options with the old ones, and withholds those a generic plan cannot use', () => {
    const onConfirmAnalyze = jest.fn();
    render(<Dialog open onClose={jest.fn()} onConfirmAnalyze={onConfirmAnalyze} />);
    fireEvent.click(screen.getByLabelText('VERBOSE'));
    fireEvent.click(screen.getByLabelText('COSTS'));
    fireEvent.click(screen.getByLabelText('SUMMARY'));
    fireEvent.click(screen.getByLabelText(/I understand EXPLAIN ANALYZE/));
    fireEvent.click(screen.getByText('Execute EXPLAIN ANALYZE'));
    expect(onConfirmAnalyze).toHaveBeenCalledWith(expect.objectContaining({
      analyze: true, buffers: true, wal: true, settings: true, verbose: true, costs: false, timing: true, summary: false,
      memory: false, serialize: false,
    }));
  });

  it('disables TIMING and SERIALIZE for a generic plan', () => {
    const onConfirmAnalyze = jest.fn();
    render(<Dialog open onClose={jest.fn()} onConfirmAnalyze={onConfirmAnalyze} />);
    fireEvent.click(screen.getByLabelText(/GENERIC_PLAN/));
    expect(screen.getByLabelText('TIMING')).toBeDisabled();
    fireEvent.click(screen.getByText('Run EXPLAIN (GENERIC_PLAN)'));
    expect(onConfirmAnalyze).toHaveBeenCalledWith(expect.objectContaining({generic_plan: true, analyze: false, serialize: false}));
  });

  it('opens on the remembered settings, reports what the person left (not what was sent) and never remembers the confirmation', () => {
    const onRemember = jest.fn();
    const onConfirmAnalyze = jest.fn();
    render(<Dialog open onClose={jest.fn()} onConfirmAnalyze={onConfirmAnalyze} onRemember={onRemember}
      initialSettings={{buffers: false, verbose: true, memory: true, generic_plan: true, serialize: 'binary', unknown: 1}} />);
    expect(screen.getByLabelText('BUFFERS')).not.toBeChecked();
    expect(screen.getByLabelText('VERBOSE')).toBeChecked();
    expect(screen.getByLabelText(/MEMORY/)).toBeChecked();
    expect(screen.getByLabelText(/I understand EXPLAIN ANALYZE/)).toBeChecked();   // generic plan does not execute
    fireEvent.click(screen.getByText('Run EXPLAIN (GENERIC_PLAN)'));
    expect(onRemember).toHaveBeenCalledWith(expect.objectContaining({
      buffers: false, verbose: true, memory: true, generic_plan: true, serialize: 'binary', wal: true,
    }));
    expect(onRemember.mock.calls[0][0]).not.toHaveProperty('consent');
    expect(onConfirmAnalyze).toHaveBeenCalledWith(expect.objectContaining({serialize: false, wal: false}));
  });
});
