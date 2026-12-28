/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Design & Planning icon bar and menus (docs/DESIGN_PLANNING.md section 3 and DP-D16, docs/UI_PATTERNS.md sections 5 and 6): three tabs, Home, the surface of the open design (Model or
// Cube) and View. Home has the groups Create, Document and Customise. A control for something planned is shown disabled with its reason in the hover text (DP-D9); an item that does not apply is
// absent from a menu (there is no Document menu until documents exist). Edit and Diagram act on the open designer through the same designer events its own toolbar uses, so they are enabled only
// when a design is open. Every control names a registered action with a handler.

import gettext from 'sources/gettext';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../../actions/t_actions';

export const DESIGN_APPLICATION = 'design-planning';
export const DESIGN_HANDLERS = Object.freeze([
  'home', 'dictionary', 'documents', 'newModel', 'newCube', 'closeDesign', 'refresh', 'customise', 'toggleLeftDrawer', 'toggleRightDrawer',
  'cut', 'copy', 'paste', 'pointer', 'marquee', 'align', 'layers', 'checkpoints',
]);
const PLANNED = gettext('Planned, not available yet. Choose it in the Design Navigator to see what it waits on.');

export function buildDesignPlanningTiB({pfx, state: s, handlers: h}) {
  const actions = [];
  const reg = (suffix, icon, text, invoke, {enabled = true, hint} = {}) => {
    const id = `${pfx}.${suffix}`;
    actions.push({id, icon, application: DESIGN_APPLICATION, defaultText: text, defaultHint: hint || text, focusScoped: true,
      status: enabled ? T_ACTION_STATUS.ENABLED : T_ACTION_STATUS.DISABLED, target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke}});
    return id;
  };
  const open = Boolean(s.hasDesign);
  const needOpen = gettext('Open a model or a cube first.');

  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), {hint: gettext('Go to the Home of Design & Planning')});
  const newModel = reg('create.model', 'tib.new_model', gettext('New data model'), () => h.newModel(), {hint: gettext('Blank, from a template, from a database or from SQL or DBML')});
  const newCube = reg('create.cube', 'tib.new_cube', gettext('New cube'), () => h.newCube(), {hint: gettext('Dimensions, measures, hierarchies and KPIs')});
  const newLandscape = reg('create.landscape', 'tib.new_landscape', gettext('New landscape'), () => {}, {enabled: false, hint: PLANNED});
  const newWhiteboard = reg('create.whiteboard', 'tib.new_whiteboard', gettext('New whiteboard'), () => {}, {enabled: false, hint: PLANNED});
  const newMindMap = reg('create.mindmap', 'tib.new_mind_map', gettext('New mind map'), () => {}, {enabled: false, hint: PLANNED});
  const newDocument = reg('document.new', 'tib.new_document', gettext('New document'), () => h.documents(), {hint: gettext('Write a Markdown document in a project, with links to models, cubes and dictionary entries')});
  const dictionary = reg('document.dictionary', 'tib.data_dictionary', gettext('Data dictionary'), () => h.dictionary(), {hint: gettext('Tables and columns of a model with their descriptions, owners and sensitivity')});
  const publish = reg('document.publish', 'tib.publish_report', gettext('Publish through Reporting'), () => h.documents(), {hint: gettext('Write a document or a data dictionary as PDF, Word, ODT, HTML or Markdown with the Reporting writers')});
  const customise = reg('customise.page', 'tib.settings', gettext('Customise this Home'), () => h.customise(), {hint: gettext('Show, hide and reorder the bands of the Home; kept in this browser')});
  const refresh = reg('customise.refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), {hint: gettext('Read the design store again')});

  const close = reg('item.close', 'tib.close_design', gettext('Close the design'), () => h.closeDesign(), {enabled: open, hint: open ? gettext('Close the open design and return to Home') : needOpen});
  const tool = (suffix, icon, text, name) => reg(`tool.${suffix}`, icon, text, () => h[name](), {enabled: open, hint: open ? text : needOpen});
  const cut = tool('cut', 'tib.cut', gettext('Cut'), 'cut');
  const copy = tool('copy', 'tib.copy', gettext('Copy'), 'copy');
  const paste = tool('paste', 'tib.paste', gettext('Paste'), 'paste');
  const pointer = tool('pointer', 'tib.canvas_pointer', gettext('Select'), 'pointer');
  const marquee = tool('marquee', 'tib.canvas_marquee', gettext('Select an area'), 'marquee');
  const align = tool('align', 'tib.canvas_align', gettext('Align'), 'align');
  const layers = tool('layers', 'tib.layers', gettext('Layers'), 'layers');
  const checkpoints = tool('checkpoints', 'tib.checkpoint_diff', gettext('Checkpoints and history'), 'checkpoints');

  const leftDrawer = reg('view.left', 'tib.pane_primary', gettext('Design Navigator'), () => h.toggleLeftDrawer(), {hint: gettext('Show or hide the Design Navigator')});
  const rightDrawer = reg('view.right', 'tib.pane_secondary', gettext('Properties and history'), () => h.toggleRightDrawer(), {hint: gettext('Show or hide the properties, notes and history of the open design')});

  const itemTab = open ? [{
    id: `${pfx}.tab.item`, label: s.kind === 'cube' ? gettext('Cube') : gettext('Model'),
    groups: [
      {id: 'design', label: gettext('Design'), controls: [{id: close, actionId: close, size: 'large'}, {id: checkpoints, actionId: checkpoints}]},
      {id: 'select', label: gettext('Select'), controls: [{id: pointer, actionId: pointer, size: 'large'}, marquee, align, layers]},
      {id: 'clipboard', label: gettext('Clipboard'), controls: [{id: paste, actionId: paste, size: 'large'}, cut, copy]},
    ],
  }] : [];
  const ribbonTabs = [
    {
      id: `${pfx}.tab.home`, label: gettext('Home'),
      groups: [
        {id: 'create', label: gettext('Create'), controls: [{id: newModel, actionId: newModel, size: 'large'}, newCube, newLandscape, newWhiteboard, newMindMap]},
        {id: 'document', label: gettext('Document'), controls: [{id: newDocument, actionId: newDocument, size: 'large'}, dictionary, publish]},
        {id: 'customise', label: gettext('Customise'), controls: [{id: customise, actionId: customise, size: 'large'}, refresh]},
      ],
    },
    ...itemTab,
    {
      id: `${pfx}.tab.view`, label: gettext('View'),
      groups: [
        {id: 'go', label: gettext('Go to'), controls: [{id: home, actionId: home, size: 'large'}]},
        {id: 'drawers', label: gettext('Drawers'), controls: [{id: leftDrawer, actionId: leftDrawer, size: 'large'}, rightDrawer]},
      ],
    },
  ];
  return {actions, ribbonTabs};
}

// The menus: Design (10), Edit (20), Diagram (30), View (40). Diagram and Edit act on the open designer; the Document menu arrives with documents.
export function buildDesignPlanningMenus(pfx, {hasDesign = false} = {}) {
  const item = (suffix, label, iconKey, index) => ({id: `${pfx}.${suffix}`, actionId: `${pfx}.${suffix}`, label, iconKey, index});
  const out = [
    {name: 'design-planning-design', label: gettext('Design'), index: 10, items: [
      item('home', gettext('Home'), 'tib.home', 5), item('create.model', gettext('New data model'), 'tib.new_model', 10), item('create.cube', gettext('New cube'), 'tib.new_cube', 20),
      ...(hasDesign ? [item('item.close', gettext('Close the design'), 'tib.close_design', 30)] : []), item('customise.refresh', gettext('Refresh'), 'tib.refresh', 40),
    ]},
  ];
  if (hasDesign) {
    out.push({name: 'design-planning-edit', label: gettext('Edit'), index: 20, items: [
      item('tool.cut', gettext('Cut'), 'tib.cut', 10), item('tool.copy', gettext('Copy'), 'tib.copy', 20), item('tool.paste', gettext('Paste'), 'tib.paste', 30)]});
    out.push({name: 'design-planning-diagram', label: gettext('Diagram'), index: 30, items: [
      item('tool.pointer', gettext('Select'), 'tib.canvas_pointer', 10), item('tool.marquee', gettext('Select an area'), 'tib.canvas_marquee', 20), item('tool.align', gettext('Align'), 'tib.canvas_align', 30),
      item('tool.layers', gettext('Layers'), 'tib.layers', 40), item('tool.checkpoints', gettext('Checkpoints and history'), 'tib.checkpoint_diff', 50)]});
  }
  out.push({name: 'design-planning-view', label: gettext('View'), index: 40, items: [
    item('home', gettext('Home'), 'tib.home', 10), item('view.left', gettext('Design Navigator'), 'tib.pane_primary', 20), item('view.right', gettext('Properties and history'), 'tib.pane_secondary', 30),
    item('customise.page', gettext('Customise this Home'), 'tib.settings', 40)]});
  return out;
}
