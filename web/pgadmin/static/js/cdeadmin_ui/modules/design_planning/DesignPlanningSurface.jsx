/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Design & Planning work area (docs/DESIGN_PLANNING.md section 3, docs/UI_PATTERNS.md UI-D1): Home is the first tab and is always there; a model or a cube chosen in the Design Navigator
// opens its designer as a second tab that can be closed; a planned surface opens its status page. The designers are the existing ones (ERDDesignerSurface, CubeDesignerSurface) on the
// same design store, so the module is one place, not three applications.

import {useEffect, useMemo, useRef} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {DesignStoreClient} from '../../integrations/ddn/sharedDesignLibrary';
import {ERDDesignerSurface} from '../../integrations/ddn/ERDDesignerSurface';
import {CubeDesignerSurface} from '../../integrations/ddn/CubeDesignerSurface';
import DesignPlanningHome from './DesignPlanningHome';
import PlannedSurface from './PlannedSurface';
import DataDictionary from './DataDictionary';
import DocumentsPanel from './DocumentsPanel';
import {plannedSurface} from './plannedSurfaces';
import {designSelection, useDesignSelection} from './designSelection';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';
import {HOME_CUSTOMISE_EVENT} from '../../shell/home/HomePage';
import {requestERDModelCreate} from '../../integrations/ddn/ERDModelsNavigator';
import {requestCubeCreate} from '../../integrations/ddn/CubesNavigator';
import {buildDesignPlanningMenus, buildDesignPlanningTiB} from './designPlanningTib';

const KIND_WORD = {erd: () => gettext('Model'), cube: () => gettext('Cube')};

export default function DesignPlanningSurface({client}) {
  const selection = useDesignSelection();
  const designs = useMemo(() => client || new DesignStoreClient(), [client]);
  useEffect(() => { designSelection.changed(); }, []);
  const item = selection.open;
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const itemRef = useRef(item);
  itemRef.current = item;

  // The same designer events the designer's own toolbar sends, so Edit and Diagram act on the open designer.
  const tool = (name) => () => {
    const open = itemRef.current;
    if (!open || typeof window === 'undefined') return;
    window.dispatchEvent(new CustomEvent('scratchrobin:designer-tool-action', {detail: {appId: open.kind === 'cube' ? 'cube-designer' : 'erd-designer', tool: name}}));
  };
  const handlers = {
    home: () => designSelection.home(), dictionary: () => designSelection.showDictionary(), documents: () => designSelection.showDocuments(), newModel: () => requestERDModelCreate(), newCube: () => requestCubeCreate(), closeDesign: () => designSelection.closeItem(),
    refresh: () => designSelection.changed(),
    customise: () => { designSelection.home(); setTimeout(() => window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: 'design-planning'}})), 0); },
    toggleLeftDrawer: () => shellRef.current?.toggleLeftDrawer?.(), toggleRightDrawer: () => shellRef.current?.actionsRegistry?.execute?.('shell.right_drawer.toggle'),
    cut: tool('cut'), copy: tool('copy'), paste: tool('paste'), pointer: tool('pointer'), marquee: tool('marquee'), align: tool('align'), layers: tool('layers'), checkpoints: tool('checkpoints'),
  };
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  const tibKey = `${Boolean(item)}:${item?.kind || ''}`;
  useEffect(() => {
    const current = shellRef.current;
    if (!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map((name) => [name, (...args) => handlersRef.current[name](...args)]));
    const {actions, ribbonTabs} = buildDesignPlanningTiB({pfx: `design-planning.${instId}`, state: {hasDesign: Boolean(item), kind: item?.kind}, handlers: proxy});
    current.updateInstance(instId, {actions, ribbonTabs, menus: buildDesignPlanningMenus(`design-planning.${instId}`, {hasDesign: Boolean(item)}), ribbonMode: 'ms-grouped', useUnderTabs: true,
      renderStatus: () => <span aria-label={gettext('Status')}>{item ? `${item.name || item.designId} · ${item.kind === 'cube' ? gettext('cube') : gettext('model')}` : gettext('Design & Planning · Home')}</span>});
  // tibKey stands for the open design, which is rebuilt on every render.
  }, [instId, tibKey]);
  const tabs = [['home', gettext('Home')], ['dictionary', gettext('Data dictionary')], ['documents', gettext('Documents')], ...(item ? [['item', `${(KIND_WORD[item.kind] || (() => ''))()}: ${item.name || item.designId}`]] : []),
    ...(selection.planned && plannedSurface(selection.planned) ? [['planned', plannedSurface(selection.planned).label]] : [])];
  const Surface = item?.kind === 'cube' ? CubeDesignerSurface : ERDDesignerSurface;
  return (
    <Box data-testid="design-planning-surface" sx={{display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0}}>
      <Box role="tablist" aria-label={gettext('Design & Planning')} sx={{display: 'flex', gap: '6px', padding: '6px 8px', borderBottom: '1px solid', borderColor: 'divider'}}>
        {tabs.map(([id, label]) => (
          <Button key={id} role="tab" aria-selected={selection.tab === id} intent={selection.tab === id ? 'primary' : 'neutral'}
            onClick={() => (id === 'home' ? designSelection.home() : designSelection.set({tab: id}))}>{label}</Button>))}
        {item ? <Button aria-label={gettext('Close the open design')} onClick={() => designSelection.closeItem()}>×</Button> : null}
      </Box>
      <Box sx={{flex: 1, minHeight: 0, overflow: 'auto'}}>
        {selection.tab === 'home' ? <DesignPlanningHome client={designs} refreshKey={selection.changes} /> : null}
        {selection.tab === 'item' && item ? <Surface key={`${item.kind}:${item.designId}`} client={designs} projectId={item.projectId} designId={item.designId} /> : null}
        {selection.tab === 'documents' ? <DocumentsPanel client={designs} /> : null}
        {selection.tab === 'dictionary' ? <DataDictionary client={designs} open={item?.kind === 'erd' ? item : null} /> : null}
        {selection.tab === 'planned' && selection.planned ? <PlannedSurface id={selection.planned} /> : null}
      </Box>
    </Box>
  );
}

DesignPlanningSurface.propTypes = {client: PropTypes.object};
