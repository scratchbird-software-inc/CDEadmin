/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Design Navigator (docs/DESIGN_PLANNING.md section 3, mockup design_planning/00-home.html): the module's left drawer, one place for everything it designs, in the mockup's order:
// Models, Diagrams, Landscapes, Whiteboards, Mind maps, Documents, Cubes, Data dictionary. The three that work (Models, Diagrams, Cubes) hold the existing navigators with their create and
// import flows; choosing a model or a cube opens its designer in the work area. A surface that is not built is listed with the word PLANNED and opens its status page (the honesty rule
// DP-D9): it is never hidden and never offered as working.

import {useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {StatusMark} from '../../status/StatusMark';
import {ERDModelsNavigator} from '../../integrations/ddn/ERDModelsNavigator';
import {CubesNavigator} from '../../integrations/ddn/CubesNavigator';
import {DiagramsNavigator} from '../../integrations/ddn/DiagramsNavigator';
import {useProjectShell} from '../../shell/ProjectShell';
import {designSelection, useDesignSelection} from './designSelection';

const ORDER = [
  {id: 'models', label: () => gettext('Models'), live: 'erd'}, {id: 'diagrams', label: () => gettext('Diagrams'), live: 'diagrams'},
  {id: 'landscapes', label: () => gettext('Landscapes')}, {id: 'whiteboards', label: () => gettext('Whiteboards')}, {id: 'mindmaps', label: () => gettext('Mind maps')},
  {id: 'documents', label: () => gettext('Documents')}, {id: 'cubes', label: () => gettext('Cubes'), live: 'cube'}, {id: 'dictionary', label: () => gettext('Data dictionary')},
];

const name = (design) => design?.name || design?.title || design?.id || '';

function Row({label, selected, onClick, planned, expanded, expandable}) {
  return (
    <Box component="button" type="button" role="treeitem" aria-selected={selected} aria-expanded={expandable ? expanded : undefined} onClick={onClick}
      sx={{display: 'flex', width: '100%', justifyContent: 'space-between', alignItems: 'center', gap: '8px', padding: '6px 10px', border: 0, textAlign: 'left',
        background: selected ? 'var(--sr-surface-selected)' : 'transparent', color: 'text.primary', font: 'inherit', fontSize: '0.8125rem', cursor: 'pointer'}}>
      <span>{expandable ? (expanded ? '▾ ' : '▸ ') : ''}{label}</span>
      {planned ? <StatusMark state="planned" /> : null}
    </Box>
  );
}
Row.propTypes = {label: PropTypes.string.isRequired, selected: PropTypes.bool, onClick: PropTypes.func.isRequired, planned: PropTypes.bool, expanded: PropTypes.bool, expandable: PropTypes.bool};

export default function DesignNavigator({client}) {
  const selection = useDesignSelection();
  const shell = useProjectShell();
  const [open, setOpen] = useState(() => new Set(['models', 'cubes']));
  const toggle = (id) => setOpen((now) => { const next = new Set(now); if (next.has(id)) next.delete(id); else next.add(id); return next; });
  const opened = (kind) => (projectId, design) => designSelection.openItem({kind, projectId, designId: design.id, name: name(design)});
  return (
    <Box role="tree" aria-label={gettext('Design Navigator')} data-testid="design-navigator" sx={{height: '100%', overflow: 'auto'}}>
      <Row label={gettext('Home')} selected={selection.tab === 'home'} onClick={() => designSelection.home()} />
      {ORDER.map((entry) => {
        if (entry.id === 'documents') {
          return <Row key={entry.id} label={entry.label()} selected={selection.tab === 'documents'} onClick={() => designSelection.showDocuments()} />;
        }
        if (entry.id === 'dictionary') {
          return <Row key={entry.id} label={entry.label()} selected={selection.tab === 'dictionary'} onClick={() => designSelection.showDictionary()} />;
        }
        if (!entry.live) {
          return <Row key={entry.id} label={entry.label()} planned selected={selection.tab === 'planned' && selection.planned === entry.id} onClick={() => designSelection.openPlanned(entry.id)} />;
        }
        const expanded = open.has(entry.id);
        return (
          <div key={entry.id}>
            <Row label={entry.label()} expandable expanded={expanded} onClick={() => toggle(entry.id)} />
            {expanded ? (
              <Box role="group" sx={{borderTop: '1px solid', borderBottom: '1px solid', borderColor: 'divider', maxHeight: '45vh', overflow: 'auto'}}>
                {entry.live === 'erd' ? <ERDModelsNavigator designClient={client} onOpenModel={opened('erd')} /> : null}
                {entry.live === 'cube' ? <CubesNavigator designClient={client} onOpenCube={opened('cube')} /> : null}
                {entry.live === 'diagrams' ? <DiagramsNavigator /> : null}
              </Box>) : null}
          </div>);
      })}
      <Row label={gettext('Screen meshes')} onClick={() => shell?.openApplication?.('screen-mesh-designer')} />
      <Row label={gettext('More notations')} planned selected={selection.tab === 'planned' && selection.planned === 'notations'} onClick={() => designSelection.openPlanned('notations')} />
      <Row label={gettext('Model and files')} planned selected={selection.tab === 'planned' && selection.planned === 'modelfiles'} onClick={() => designSelection.openPlanned('modelfiles')} />
    </Box>
  );
}

DesignNavigator.propTypes = {client: PropTypes.object};
