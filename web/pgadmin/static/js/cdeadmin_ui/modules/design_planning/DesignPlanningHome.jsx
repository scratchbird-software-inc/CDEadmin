/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Design & Planning Home (docs/UI_HOME_DESIGNS.md, mockup design_planning/00-home.html): models, cubes and diagrams at a glance, what awaits acceptance, where you left off, how to start,
// design status, and what is still planned. It reads the design store; a figure with no source (the dictionary coverage) is unknown, not zero. A design opens in the work area.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from '../../shell/home/HomePage';
import {requestERDModelCreate} from '../../integrations/ddn/ERDModelsNavigator';
import {requestCubeCreate} from '../../integrations/ddn/CubesNavigator';
import {designSelection} from './designSelection';
import {PLANNED_SURFACES} from './plannedSurfaces';

export const STATUS_WORD = {draft: 'DRAFT', in_progress: 'IN PROGRESS', in_review: 'IN REVIEW', accepted: 'ACCEPTED'};
const OPENABLE = new Set(['erd', 'cube']);

export default function DesignPlanningHome({client, refreshKey = 0}) {
  const load = useCallback(async () => {
    const answer = await client.listAllDesigns();
    const items = (Array.isArray(answer) ? answer : (answer?.designs || answer?.items || [])).map((d) => ({...d, status: d.head_status || d.status}));
    const of = (...kinds) => items.filter((d) => kinds.includes(d.kind));
    const review = items.filter((d) => d.status === 'in_review');
    const open = (d) => (OPENABLE.has(d.kind) ? () => designSelection.openItem({kind: d.kind, projectId: d.project_id, designId: d.id, name: d.name || d.title || d.id}) : undefined);
    const label = (d) => d.name || d.title || d.id;
    return {
      glance: [
        {id: 'models', value: of('erd').length, label: gettext('Models')}, {id: 'cubes', value: of('cube').length, label: gettext('Cubes')},
        {id: 'review', value: review.length, label: gettext('In review'), tone: review.length ? 'warn' : 'neutral'},
        {id: 'designs', value: items.length, label: gettext('Designs in all')},
        {id: 'planned', value: PLANNED_SURFACES.length, label: gettext('Surfaces planned')},
        {id: 'dict', value: 0, unknown: true, label: gettext('Dictionary described')},
      ],
      attention: review.slice(0, 5).map((d) => ({id: d.id, label: `${label(d)} ${gettext('awaits acceptance')}`, detail: d.kind, severity: 'warning', when: d.updated_at, onOpen: open(d)})),
      recent: [...items].filter((d) => OPENABLE.has(d.kind)).sort((a, b) => String(b.updated_at || '').localeCompare(String(a.updated_at || ''))).slice(0, 5)
        .map((d) => ({id: d.id, label: label(d), detail: `${d.kind === 'erd' ? gettext('model') : gettext('cube')} · ${STATUS_WORD[d.status] || d.status || ''}`, when: d.updated_at, onOpen: open(d)})),
      panels: [
        {id: 'status', title: gettext('Design status'), note: `${items.length} ${gettext('designs')}`, bar: ['draft', 'in_progress', 'in_review', 'accepted'].map((s, i) => ({
          label: STATUS_WORD[s], value: items.filter((d) => d.status === s).length, color: ['#6b7280', '#9ca3af', '#b45309', '#2e7d32'][i]})), empty: gettext('No designs yet.')},
        {id: 'planned', title: gettext('Still planned'), lines: PLANNED_SURFACES.map((s) => ({id: s.id, label: s.label, state: 'planned', detail: s.summary.split('.')[0]}))},
      ],
    };
  }, [client]);
  const start = [
    {id: 'model', label: gettext('New data model'), hint: gettext('blank, from a template, from a database or from SQL or DBML'), onClick: () => requestERDModelCreate()},
    {id: 'cube', label: gettext('New cube'), hint: gettext('dimensions, measures, hierarchies'), onClick: () => requestCubeCreate()},
    {id: 'documents', label: gettext('New document'), hint: gettext('Markdown with a live preview'), onClick: () => designSelection.showDocuments()},
    ...[['landscapes', gettext('New landscape'), gettext('servers, databases and hosts with live status')], ['whiteboards', gettext('New whiteboard'), gettext('sketch before you know the details')],
      ['mindmaps', gettext('New mind map'), gettext('plan and link to work and assets')]]
      .map(([id, l, h]) => ({id, label: l, hint: h, disabled: true, reason: gettext('Planned, not available yet. Choose it in the navigator to see what it waits on.')})),
  ];
  return <HomePage attentionFirst moduleId="design-planning" title={gettext('Design & Planning')} load={load} start={start} refreshKey={refreshKey}
    empty={{attention: gettext('No design awaits acceptance.'), recent: gettext('No designs yet. Start a data model or a cube.'), panelsTitle: gettext('Design status and what is planned')}}
    learn={[{id: 'levels', label: gettext('Four levels'), hint: gettext('A model has conceptual, logical, physical and deployment levels, kept in one document with stable identities.')},
      {id: 'accept', label: gettext('Nothing applies to a database directly'), hint: gettext('An accepted design produces a change plan that reaches a database only through reviewed operations.')}]} />;
}

DesignPlanningHome.propTypes = {client: PropTypes.object.isRequired, refreshKey: PropTypes.number};
