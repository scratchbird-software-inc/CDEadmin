/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Work Navigator (docs/PROJECT_MANAGER.md PM-D19): the Project Manager's left drawer. One root, Projects, holds
//   * Shared assets: every asset type (equipment, locations, staff, vehicles, software and the rest) with its count, shared by all projects;
//   * one branch for each project (a project inside a project is a branch of it), each with a branch for every area of the project.
// Choosing a node tells the work area which tab to show and which project it is for (workSelection.projectId). The asset, plan and support stores are not
// yet divided by project, so a project's area opens the same screen with the project named in the title bar; narrowing the data to the project is not built.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {ProjectAssetClient} from '../../projects/ProjectAssetClient';
import {WorkClient, workErrorMessage} from './workClient';
import {useWorkSelection, workSelection} from './workSelection';

// The areas of a project, in the order a person works through them; ``tab`` is the screen that opens.
export const PROJECT_AREAS = Object.freeze([
  {id: 'plan', label: gettext('Plan'), tab: 'plan'},
  {id: 'work', label: gettext('Work and on call'), tab: 'support'},
  {id: 'incidents', label: gettext('Incidents'), tab: 'incidents'},
  {id: 'systems', label: gettext('Systems'), tab: 'systems'},
  {id: 'schedules', label: gettext('Schedules'), tab: 'schedule'},
  {id: 'people', label: gettext('People'), tab: 'people'},
]);

export function projectTree(projects) {
  const byParent = new Map();
  const known = new Set((projects || []).map((p) => p.project_id));
  for (const project of projects || []) {
    const parent = project.parent_project_id && known.has(project.parent_project_id) ? project.parent_project_id : '';
    if (!byParent.has(parent)) byParent.set(parent, []);
    byParent.get(parent).push(project);
  }
  const build = (parent, seen) => (byParent.get(parent) || []).filter((p) => !seen.has(p.project_id))
    .sort((a, b) => String(a.name).localeCompare(String(b.name)))
    .map((p) => ({...p, children: build(p.project_id, new Set([...seen, p.project_id]))}));
  return build('', new Set());
}

export default function WorkNavigator({client, projectsClient}) {
  const work = useMemo(() => client || new WorkClient(), [client]);
  const projectApi = useMemo(() => projectsClient || new ProjectAssetClient(), [projectsClient]);
  const selection = useWorkSelection();
  const [types, setTypes] = useState([]);
  const [projects, setProjects] = useState([]);
  const [error, setError] = useState(null);
  const [expanded, setExpanded] = useState(() => new Set(['root', 'shared']));
  const toggle = (id) => setExpanded((previous) => { const next = new Set(previous); if (next.has(id)) next.delete(id); else next.add(id); return next; });

  useEffect(() => {
    let live = true;
    work.types().then((list) => { if (live) { setTypes(list); setError(null); } }).catch((e) => { if (live) setError(workErrorMessage(e)); });
    return () => { live = false; };
  }, [work, selection.changes]);
  useEffect(() => {
    let live = true;
    Promise.resolve().then(() => projectApi.listProjects()).then((list) => { if (live) setProjects(Array.isArray(list) ? list : (list?.projects || [])); }).catch(() => { if (live) setProjects([]); });
    return () => { live = false; };
  }, [projectApi]);

  const tree = useMemo(() => projectTree(projects), [projects]);
  const projectRows = (nodes, level) => nodes.flatMap((project) => {
    const id = `project:${project.project_id}`;
    const open = expanded.has(id);
    const rows = [<TreeRow key={id} level={level} label={project.name} expandable expanded={open} onToggle={() => toggle(id)}
      selected={selection.projectId === project.project_id && selection.tab === 'home'} onSelect={() => { setExpanded((previous) => new Set(previous).add(id)); workSelection.set({projectId: project.project_id, projectName: project.name, tab: 'home', typeId: null}); }} />];
    if (open) {
      PROJECT_AREAS.forEach((area) => rows.push(
        <TreeRow key={`${id}:${area.id}`} level={level + 1} label={area.label}
          selected={selection.projectId === project.project_id && selection.tab === area.tab}
          onSelect={() => workSelection.set({projectId: project.project_id, projectName: project.name, tab: area.tab, typeId: null})}
          onOpen={() => workSelection.set({projectId: project.project_id, projectName: project.name, tab: area.tab, typeId: null})} />));
      rows.push(...projectRows(project.children, level + 1));
    }
    return rows;
  });

  return (
    <Box role="tree" aria-label="Work Navigator" data-testid="work-navigator">
      <TreeRow level={1} label={gettext('Projects')} expandable expanded={expanded.has('root')} onToggle={() => toggle('root')}
        selected={selection.tab === 'home' && !selection.projectId} onSelect={() => workSelection.set({tab: 'home', projectId: null, projectName: '', typeId: null})} />
      {expanded.has('root') ? (
        <>
          <TreeRow level={2} label={gettext('Shared assets')} expandable expanded={expanded.has('shared')} onToggle={() => toggle('shared')}
            selected={selection.tab === 'assets' && !selection.typeId && !selection.projectId} onSelect={() => workSelection.set({tab: 'assets', projectId: null, projectName: '', typeId: null})} />
          {expanded.has('shared') ? types.map((type) => (
            <TreeRow key={type.id} level={3} label={type.name} trailing={typeof type.asset_count === 'number' ? String(type.asset_count) : undefined}
              selected={selection.typeId === type.id} onSelect={() => workSelection.set({typeId: type.id, tab: 'assets', projectId: null, projectName: ''})}
              onOpen={() => workSelection.set({typeId: type.id, tab: 'assets', projectId: null, projectName: ''})} />
          )) : null}
          {projectRows(tree, 2)}
        </>
      ) : null}
      {error ? <div role="alert" style={{padding: 8}}>{error}</div> : null}
    </Box>
  );
}

WorkNavigator.propTypes = {client: PropTypes.object, projectsClient: PropTypes.object};
