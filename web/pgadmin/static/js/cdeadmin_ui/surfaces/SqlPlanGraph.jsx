/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* The one plan view of the SQL Editor: an operator tree with the selected operator's native facts. ``graph`` is the shared plan graph. */

import PropTypes from 'prop-types';
import {useState} from 'react';
import gettext from 'sources/gettext';
import {Box, Grid, Panel, Stack} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {Badge} from '../feedback/Indicators';
import FormReference from '../navigation/FormReference';
import {slowestNodes} from './sqlPostgresPlan';

function PlanTreeItem({id, graph, selectedId, onSelect}) {
  const node = graph.nodes[id];
  const [expanded, setExpanded] = useState(true);
  return (
    <li role="treeitem" aria-label={node.label} aria-selected={selectedId === id} style={{listStyle: 'none', marginTop: 6}}>
      <Stack direction="row" gap="compact" style={{alignItems: 'flex-start'}}>
        {node.children.length > 0 && (
          <Button size="small" intent="neutral" onClick={() => setExpanded((v) => !v)}>
            {expanded ? '−' : '+'}
          </Button>
        )}
        <button
          type="button"
          onClick={() => onSelect(id)}
          style={{
            textAlign: 'left',
            padding: '6px 10px',
            border: selectedId === id ? '2px solid var(--sr-accent-primary, #2563eb)' : '1px solid var(--sr-border-default, #ccc)',
            background: 'var(--sr-surface-elevated, transparent)',
            color: 'inherit',
            borderRadius: 4,
            cursor: 'pointer',
            width: '100%',
          }}
        >
          <div style={{fontWeight: 600, fontSize: '0.82rem'}}>{node.label}</div>
          <div style={{fontSize: '0.74rem', opacity: 0.8}}>
            {node.actual ? gettext('Native actual measurements') : gettext('Native optimizer estimates')}
          </div>
          {node.facts
            .filter((fact) => /cost|rows|time|loops|access_type|table_name|key$|native estimates|native actuals/i.test(fact.name))
            .slice(0, 6)
            .map((fact) => (
              <div key={fact.name} style={{fontSize: '0.75rem', fontFamily: 'monospace'}}>
                {fact.name}: {fact.value}
              </div>
            ))}
        </button>
      </Stack>
      {node.children.length > 0 && expanded && (
        <ul role="group" style={{paddingLeft: 18, margin: '4px 0 0 8px', borderLeft: '1px solid var(--sr-border-subtle, #ddd)'}}>
          {node.children.map((childId) => (
            <PlanTreeItem key={childId} id={childId} graph={graph} selectedId={selectedId} onSelect={onSelect} />
          ))}
        </ul>
      )}
    </li>
  );
}

PlanTreeItem.propTypes = {
  id: PropTypes.number.isRequired,
  graph: PropTypes.object.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
};

export default function SqlPlanGraph({graph, formKey = ''}) {
  const [selectedId, setSelectedId] = useState(0);
  if (!graph?.available) return null;
  const selectedNode = graph.nodes[selectedId] || graph.nodes[0] || null;
  const slow = slowestNodes(graph);
  return (
    <Panel variant="outlined" style={{padding: 12}} data-cdeadmin-qa-key="sql-surface.plan-graph">
      <Stack gap="standard">
        <Stack direction="row" gap="standard" style={{alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap'}}>
          <Stack direction="row" gap="standard" style={{alignItems: 'center'}}>
            <strong>{gettext('Operator Plan (%s)', graph.format)}</strong>
            <Badge label={`${graph.nodes.length} ${gettext('nodes')}`} status={graph.hasActual ? 'success' : 'info'} />
          </Stack>
          {formKey && <FormReference formKey={formKey} />}
        </Stack>

        {(graph.metadata || []).length > 0 && (
          <div style={{display: 'flex', gap: 14, flexWrap: 'wrap', fontSize: '0.78rem'}} aria-label={gettext('Plan totals')}>
            {graph.metadata.map((item) => <span key={item.name}><strong>{item.name}:</strong> {item.value}</span>)}
          </div>
        )}
        {slow.length > 0 && (
          <div style={{fontSize: '0.78rem'}} aria-label={gettext('Slowest operators')}>
            <strong>{gettext('Slowest operators (exclusive time)')}</strong>
            <ol style={{margin: '4px 0 0', paddingLeft: 20}}>
              {slow.map(({node, ms}) => (
                <li key={node.id}><button type="button" onClick={() => setSelectedId(node.id)}
                  style={{background: 'none', border: 0, padding: 0, color: 'inherit', cursor: 'pointer', textAlign: 'left'}}>
                  {node.label}</button> — {ms} ms</li>
              ))}
            </ol>
          </div>
        )}

        <Grid columns="minmax(260px, 3fr) minmax(220px, 2fr)">
          <Box style={{maxHeight: 420, overflow: 'auto', paddingRight: 6}}>
            <ul role="tree" aria-label={gettext('Operator graph')} style={{margin: 0, paddingLeft: 4}}>
              {graph.roots.map((rootId) => (
                <PlanTreeItem key={rootId} id={rootId} graph={graph} selectedId={selectedNode?.id} onSelect={setSelectedId} />
              ))}
            </ul>
          </Box>

          {selectedNode && (
            <Panel variant="outlined" style={{padding: 10, maxHeight: 420, overflow: 'auto'}} aria-label={gettext('Selected native operator')}>
              <Stack gap="compact">
                <strong>{selectedNode.label}</strong>
                <code style={{fontSize: '0.75rem'}}>{selectedNode.path}</code>
                <dl style={{margin: 0, fontSize: '0.78rem'}}>
                  {selectedNode.facts.map((fact, idx) => (
                    <div key={idx} style={{marginTop: 6}}>
                      <dt style={{fontWeight: 600}}>{fact.name}</dt>
                      <dd style={{margin: 0, fontFamily: 'monospace', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere'}}>
                        {fact.value}
                      </dd>
                    </div>
                  ))}
                </dl>
              </Stack>
            </Panel>
          )}
        </Grid>
      </Stack>
    </Panel>
  );
}

SqlPlanGraph.propTypes = {graph: PropTypes.object, formKey: PropTypes.string};
