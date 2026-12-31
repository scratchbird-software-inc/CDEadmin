/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the program itself shows: for every bar, each button's group, label, whether it can be clicked, whether clicking it reaches a handler, and the icon it shows. With it: every
// drawing in the icon catalogue, and the icons each module's Home bar chose by hand for a label. It fails when the code it reads has moved.
//
// Bars come from two places. A module with a builder has its real builder run, in every state that shows other buttons. The surfaces that write their bar inside the screen
// (the data viewer, the SQL editor, the designers, the Data Navigator) have it read from their syntax tree. A button that runs a command counts only while some screen registers it.
import fs from 'node:fs';
import {createRequire} from 'node:module';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../web/pgadmin/static/js/cdeadmin_ui');
const read = (file) => fs.readFileSync(path.join(UI, file), 'utf8');
const literal = (text, pattern, what) => { const found = text.match(pattern); if (!found) throw Error(`The icon list has moved: ${what}`); return (0, eval)(`(${found[1]})`); };
const hand = literal(read('icons/tibThreeToneCatalog.jsx'), /const TIB_HAND_DRAWN_SPECS = Object\.freeze\((\{[\s\S]*?\})\);\n/, 'TIB_HAND_DRAWN_SPECS');
// The two catalogue files are ES modules in a folder that does not say so; node reads them from copies.
const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'status-icons-'));
let specs;
try {
  const load = async (name) => { const copy = path.join(folder, `${name}.mjs`); fs.copyFileSync(path.join(UI, 'icons', `${name}.js`), copy); return import(pathToFileURL(copy).href); };
  const {composeTibIcons} = await load('tibComposedIcons');
  const {TIB_COMPOSED_RECIPES} = await load('tibComposedRecipes');
  specs = {...composeTibIcons(TIB_COMPOSED_RECIPES, hand), ...hand};
} finally { fs.rmSync(folder, {recursive: true}); }
const kebab = (name) => (name === 'viewBox' ? name : name === 'className' ? 'class' : name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`));
const escape = (value) => String(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const draw = (node) => { if (!Array.isArray(node)) return escape(node); const [tag, attributes, children] = node; return `<${tag}${Object.entries(attributes || {}).filter(([, v]) => typeof v !== 'object').map(([k, v]) => ` ${kebab(k)}="${escape(v)}"`).join('')}>${Array.isArray(children) ? children.map(draw).join('') : escape(children ?? '')}</${tag}>`; };
const svg = (spec) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${spec.nodes.map(draw).join('')}</svg>`;

const DEV = 'modules/data_developer';
const plain = (text) => text.replace(/import gettext from '[^']+';/, 'const gettext = (s) => s;').replace(/from '(?:\.\.?\/)+(?:\w+\/)*(\w+)'/g, "from './$1.mjs'");
const place = fs.mkdtempSync(path.join(os.tmpdir(), 'status-bars-'));
const out = {bars: {}, tabs: {}, large: {}, home: {}, drawings: Object.fromEntries(Object.entries(specs).map(([key, spec]) => [key, svg(spec)]))};
try {
  for (const name of ['dataDeveloperTib', 'areaBars', 'statusPages']) {
    fs.writeFileSync(path.join(place, `${name}.mjs`), read(`${DEV}/${name}.js`).replace(/import gettext from '[^']+';/, 'const gettext = (s) => s;').replace(/from '(?:\.\.?\/)+(?:\w+\/)*(\w+)'/g, "from './$1.mjs'"));
  }
  const constants = read('actions/t_actions.js').match(/export const T_ACTION_(?:STATUS|TARGET_KIND) = [\s\S]*?\}\);/g) || [];
  if (constants.length !== 2) throw Error('The action constants have moved: actions/t_actions.js');
  fs.writeFileSync(path.join(place, 't_actions.mjs'), constants.join('\n'));
  const {buildDataDeveloperTiB} = await import(pathToFileURL(path.join(place, 'dataDeveloperTib.mjs')).href);
  // For drawing a bar: the words on its tab, and which buttons are large.
  const note = (bar, tab, groups, textOf) => {
    out.tabs[bar] ||= tab;
    const large = out.large[bar] ||= [];
    for (const g of groups) for (const c of g.controls) if (c.size === 'large' && !large.some((x) => x[0] === g.label && x[1] === textOf(c))) large.push([g.label, textOf(c)]);
  };
  const {AREA_BARS} = await import(pathToFileURL(path.join(place, 'areaBars.mjs')).href);
  const draw = (state, wanted, bar) => {
    let reached = 0;
    const handlers = new Proxy({}, {get: () => () => { reached += 1; }});
    const {actions, ribbonTabs} = buildDataDeveloperTiB({pfx: 'p', state, handlers});
    const byId = Object.fromEntries(actions.map((x) => [x.id, x]));
    const tab = ribbonTabs.find((t) => t.id === `p.tab.${wanted}`);
    if (!tab) throw Error(`The bar has moved: ${JSON.stringify(state)}`);
    note(bar, tab.label, tab.groups, (c) => byId[c.actionId || c].defaultText);
    return tab.groups.flatMap((g) => g.controls.map((c) => {
      const action = byId[c.actionId || c];
      reached = 0;
      action.target.invoke();
      return {group: g.label, label: action.defaultText, enabled: action.status === 'enabled', linked: reached > 0, icon: action.icon.replace(/^tib\./, '')};
    }));
  };
  for (const id of Object.keys(AREA_BARS)) out.bars[id] = draw({tab: 'status', status: id}, 'area', id);
  for (const id of ['testdata', 'copy']) out.bars[id] = draw({tab: id}, 'surface', id);
  out.home.data_developer = Object.fromEntries((out.bars['data_developer:home'] = draw({tab: 'home'}, 'home', 'data_developer:home')).map((x) => [x.label, x.icon]));

  // ---- the other modules that have a builder --------------------------------------------------------------------------------------------------------------------------------
  fs.writeFileSync(path.join(place, 'ribbonKit.mjs'), plain(read('modules/shared/ribbonKit.js')));
  fs.writeFileSync(path.join(place, 'jobModel.mjs'), 'export const ITEM_KINDS = []; export const SORTS = [];');
  const registered = (folder) => {
    const names = new Set(), starts = [];
    for (const file of fs.readdirSync(path.join(UI, folder)).filter((f) => f.endsWith('.jsx') && !/Commands\.jsx$/.test(f))) {
      const text = read(`${folder}/${file}`);
      for (const [, name] of text.matchAll(/'([a-z][\w]*\.[\w.]+)'\s*:/g)) names.add(name);
      for (const [, name] of text.matchAll(/\[`([a-z][\w]*\.[\w.]*)\$\{/g)) starts.push(name);
    }
    return {has: (name) => names.has(name) || starts.some((x) => name.startsWith(x) && name.length > x.length)};
  };
  const all = (over) => new Proxy(over, {get: (o, k) => (k in o ? o[k] : true)});
  const MODULES = [
    {id: 'project_manager', file: 'modules/project_manager/projectManagerTib.js', build: 'buildPmTiB', states: ['home', 'systems', 'plan', 'schedule', 'people', 'incidents', 'support', 'assets', 'import'].map((tab) => ({tab}))},
    {id: 'reporting', file: 'modules/reporting/reportingTib.js', build: 'buildReportingTiB', states: [{tab: 'home'}, {tab: 'templates', templateId: 't'}, {tab: 'reports', reportId: 'r'}, {tab: 'schedules'}]},
    {id: 'health_reporter', file: 'modules/health_reporter/healthTib.js', build: 'buildHealthTiB', states: [{view: 'home'}, {view: 'import'}, {view: 'configure'}]},
    {id: 'design_planning', file: 'modules/design_planning/designPlanningTib.js', build: 'buildDesignPlanningTiB', states: [{hasDesign: false}, {hasDesign: true, kind: 'model'}, {hasDesign: true, kind: 'cube'}]},
    {id: 'analytics', file: 'modules/bi_jobs/jobsTib.js', build: 'buildJobsTiB', states: [all({trashed: false, frozen: false, level: 'manage', trashCount: 0, unread: 0, pinned: false, bookmarked: false}), all({trashed: true, trashCount: 1, unread: 0, pinned: false, bookmarked: false})]},
  ];
  for (const m of MODULES) {
    fs.writeFileSync(path.join(place, `${m.id}.mjs`), plain(read(m.file)));
    const built = (await import(pathToFileURL(path.join(place, `${m.id}.mjs`)).href))[m.build];
    if (!built) throw Error(`The builder has moved: ${m.build} in ${m.file}`);
    const available = registered(path.dirname(m.file));
    const found = {};
    for (const state of m.states) {
      let reached = 0, asked = null;
      const handlers = new Proxy({}, {get: (_o, k) => (name) => { reached += 1; if (k === 'run') asked = name; }});
      const {actions, ribbonTabs} = built({pfx: 'p', state, available, handlers});
      const byId = Object.fromEntries(actions.map((x) => [x.id, x]));
      for (const tab of ribbonTabs) {
        const bar = `${m.id}:${tab.id.split('.').at(-1)}`;
        note(bar, tab.label, tab.groups, (c) => byId[c.actionId || c.id || c].defaultText);
        for (const group of tab.groups) {
          for (const control of group.controls) {
            const action = byId[control.actionId || control.id || control];
            reached = 0; asked = null;
            action.target.invoke();
            const button = {group: group.label, label: action.defaultText, enabled: action.status === 'enabled', linked: reached > 0 && (asked === null || available.has(asked)), icon: action.icon.replace(/^tib\./, '')};
            const list = found[bar] ||= [], same = list.find((x) => x.group === button.group && x.label === button.label);
            if (!same) list.push(button);
            else if (button.enabled && !same.enabled) Object.assign(same, button);
          }
        }
      }
    }
    Object.assign(out.bars, found);
    out.home[m.id] = Object.fromEntries((found[`${m.id}:home`] || []).map((x) => [x.label, x.icon]));
  }
} finally { fs.rmSync(place, {recursive: true}); }

// ---- bars written inside a screen -----------------------------------------------------------------------------------------------------------------------------------------------
const need = createRequire(path.join(UI, '../../../../package.json'));
const own = createRequire(import.meta.url);
const {parse} = need('@babel/parser');
const traverse = need('@babel/traverse').default;
const keyOf = (p) => p.key && (p.key.name || p.key.value);
const field = (node, ...names) => node.properties.find((p) => p.type === 'ObjectProperty' && names.includes(keyOf(p)))?.value;
/** The words of gettext('...'), a plain string, or the first of two choices. */
function words(node) {
  if (!node) return null;
  if (node.type === 'StringLiteral') return node.value;
  if (node.type === 'CallExpression') return words(node.arguments[0]);
  if (node.type === 'ConditionalExpression') return words(node.consequent) || words(node.alternate);
  if (node.type === 'LogicalExpression') return words(node.left) || words(node.right);
  return null;
}
const empty = (node) => !node || (/Function/.test(node.type) && node.body.type === 'BlockStatement' && !node.body.body.length);
const never = (node, no) => node && ((node.type === 'BooleanLiteral' && node.value === Boolean(no)) || (node.type === 'MemberExpression' && node.property.name === 'DISABLED'));
function readScreen(file) {
  const ast = parse(fs.readFileSync(file, 'utf8'), {sourceType: 'module', plugins: ['jsx']});
  const named = {}, holders = {}, tabs = [];
  const action = (call) => {
    const [, icon, text, invoke, options] = call.arguments;
    if (icon?.type !== 'StringLiteral' || !words(text)) return null;
    const status = options?.type === 'ObjectExpression' ? field(options, 'status') : options;
    return {label: words(text), icon: icon.value, linked: !empty(invoke), enabled: !never(status)};
  };
  traverse(ast, {
    VariableDeclarator({node}) {
      let init = node.init;
      if (init?.type === 'ConditionalExpression') init = [init.consequent, init.alternate].find((x) => x.type === 'CallExpression') || init;
      if (init?.type === 'LogicalExpression' && init.right.type === 'CallExpression') init = init.right;
      const made = init?.type === 'CallExpression' && init.arguments.length >= 4 ? action(init) : null;
      if (made) named[node.id.name] = made;
      else if (init) holders[node.id.name] = init;
    },
    ObjectExpression({node}) {
      const groups = field(node, 'groups');
      if (groups && words(field(node, 'label'))) tabs.push({label: words(field(node, 'label')), id: words(field(node, 'id')), groups});
    },
  });
  const flat = (node, visit, depth = 0) => {
    if (!node || depth > 12) return;
    if (node.type === 'ArrayExpression') node.elements.forEach((x) => flat(x, visit, depth + 1));
    else if (node.type === 'SpreadElement') flat(node.argument, visit, depth + 1);
    else if (node.type === 'ConditionalExpression') { flat(node.consequent, visit, depth + 1); flat(node.alternate, visit, depth + 1); }
    else if (node.type === 'LogicalExpression') flat(node.right, visit, depth + 1);
    else if (node.type === 'CallExpression' && node.callee.type === 'MemberExpression') flat(node.callee.object, visit, depth + 1);
    else if (node.type === 'Identifier' && !named[node.name] && holders[node.name]) flat(holders[node.name], visit, depth + 1);
    else visit(node);
  };
  const found = {};
  for (const tab of tabs) {
    flat(tab.groups, (group) => {
      if (group.type !== 'ObjectExpression') return;
      const title = words(field(group, 'label'));
      const put = (button) => { const list = found[tab.label] ||= []; if (!list.some((x) => x.group === title && x.label === button.label)) list.push({group: title, ...button}); };
      const control = (node) => {
        if (node.type === 'Identifier' && named[node.name]) { put(named[node.name]); return; }
        if (node.type !== 'ObjectExpression') return;
        const inner = field(node, 'controls');
        if (inner) flat(inner, control);
        const actionId = field(node, 'actionId'), label = words(field(node, 'label', 'text', 'defaultText'));
        const items = field(node, 'items');
        const parent = actionId?.type === 'Identifier' ? named[actionId.name] : null;
        if (parent) put(parent);
        else if (label) put({label, icon: words(field(node, 'icon', 'iconKey')) || '', linked: Boolean(items) || !empty(field(node, 'onClick', 'invoke', 'onSelect')), enabled: !never(field(node, 'disabled'), true) && !never(field(node, 'enabled'))});
        if (items) flat(items, (x) => { if (x.type === 'ObjectExpression' && words(field(x, 'label'))) put({label: words(field(x, 'label')), icon: words(field(x, 'icon', 'iconKey')) || '', linked: parent ? parent.linked : true, enabled: true}); });
      };
      flat(field(group, 'controls', 'items'), control);
    });
  }
  return found;
}
const slug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
for (const [prefix, file] of [['data_engine_manager:sql', 'surfaces/SqlEditorSurface.jsx'], ['data_engine_manager:data', 'surfaces/DataEditSurface.jsx'], ['design_planning:model', 'integrations/ddn/ERDDesignerSurface.jsx'],
  ['design_planning:cube-designer', 'integrations/ddn/CubeDesignerSurface.jsx'], ['design_planning:mesh', 'integrations/ddn/ScreenMeshDesignerSurface.jsx']]) {
  const found = readScreen(path.join(UI, file));
  if (!Object.keys(found).length) throw Error(`The bar has moved: ${file}`);
  for (const [tab, buttons] of Object.entries(found)) { out.bars[`${prefix}:${slug(tab)}`] = buttons; out.tabs[`${prefix}:${slug(tab)}`] = tab; }
}
// The Data Navigator builds its bar for the object chosen: every page action it can add, whatever the object.
{
  const file = path.resolve(UI, '../BrowserComponent.jsx'), found = [];
  const said = {}, under = {}, sections = {};
  traverse(parse(fs.readFileSync(file, 'utf8'), {sourceType: 'module', plugins: ['jsx']}), {
    VariableDeclarator({node}) {
      if (node.id.type !== 'Identifier') return;
      const made = node.init?.type === 'ConditionalExpression' ? node.init.consequent : node.init;
      if (made?.type === 'CallExpression' && made.callee.name === 'regSubControl') {        // the Dashboard and Properties tabs under it: (name, icon, text, hint, what it does)
        const [name, icon, text, , invoke] = made.arguments;
        under[node.id.name] = {label: words(text), key: words(name), enabled: true, linked: !empty(invoke), icon: words(icon).replace(/^tib\./, '')};
      } else if (node.init?.type === 'ArrayExpression') sections[node.id.name] = node.init;
      else if (words(node.init)) said[node.id.name] = words(node.init);
    },
    ObjectExpression({node}) {
      const label = words(field(node, 'label')), controls = field(node, 'controls');
      if (label && controls) for (const x of (controls.type === 'Identifier' ? sections[controls.name] : controls)?.elements || []) {
        const name = x.type === 'SpreadElement' ? x.argument.consequent?.elements?.[0]?.name : x.name;
        if (under[name]) under[name].group = label;
      }
    },
    CallExpression({node}) {
      if (!/^push\w*Action$/.test(node.callee.name || '') || node.arguments[0]?.type !== 'ObjectExpression') return;
      const o = node.arguments[0], text = field(o, 'text'), label = words(text) || said[text?.name] || words(field(o, 'hint')) || words(field(o, 'key'));
      if (label && !found.some((x) => x.label === label && x.key === words(field(o, 'key')))) found.push({group: node.callee.name.replace(/^push|Action$/g, ''), label, key: words(field(o, 'key')), enabled: !never(field(o, 'enabled')), linked: !empty(field(o, 'invoke')), icon: (words(field(o, 'icon')) || '').replace(/^tib\./, '')});
    },
  });
  if (!found.length) throw Error('The bar has moved: BrowserComponent.jsx');
  out.bars['data_engine_manager:navigator'] = found;
  for (const [bar, start] of [['dashboard', 'dash_'], ['properties', 'props_']]) {
    const own = out.bars[`data_engine_manager:${bar}`] = Object.values(under).filter((x) => x.key.startsWith(start) && x.group);
    if (!own.length) throw Error(`The bar has moved: ${bar} in BrowserComponent.jsx`);
  }
}
Object.assign(out.tabs, {'data_engine_manager:navigator': 'Data Navigator', 'data_engine_manager:dashboard': 'Dashboard', 'data_engine_manager:properties': 'Properties'});

// The tabs that say their bar in one literal: a list of actions, each held under a name, and a bar that names them.
{
  const place = (bar, tab, list) => { if (!list.length) throw Error(`The bar has moved: ${bar}`); out.bars[bar] = list; out.tabs[bar] = tab; };
  const tree = parse(fs.readFileSync(path.resolve(UI, '../BrowserComponent.jsx'), 'utf8'), {sourceType: 'module', plugins: ['jsx']});
  const wanted = {'cli-home': 'data_engine_manager:command-line', 'project-explorer-home': 'project_manager:project-explorer'};
  traverse(tree, {
    ObjectExpression({node}) {
      const tabs = field(node, 'ribbonTabs'), actions = field(node, 'actions');
      if (tabs?.type !== 'ArrayExpression' || actions?.type !== 'ArrayExpression') return;
      const known = Object.fromEntries(actions.elements.filter((x) => field(x, 'id')?.type === 'Identifier').map((x) => [field(x, 'id').name, {label: words(field(x, 'defaultText')), icon: words(field(x, 'icon')) || '', enabled: true, linked: !empty(field(field(x, 'target'), 'invoke'))}]));
      for (const tab of tabs.elements) {
        const bar = wanted[words(field(tab, 'id'))];
        if (bar) place(bar, words(field(tab, 'label')), field(tab, 'groups').elements.flatMap((g) => field(g, 'controls').elements.map((c) => ({group: words(field(g, 'label')), ...known[c.name]}))));
      }
    },
  });
  for (const bar of Object.values(wanted)) if (!out.bars[bar]) throw Error(`The bar has moved: ${bar}`);
  // The debugger hands its bar to the shell; its buttons are on while something is being debugged.
  const found = [];
  let panels = [];
  traverse(parse(fs.readFileSync(path.resolve(UI, '../../../tools/debugger/static/js/components/ToolBar.jsx'), 'utf8'), {sourceType: 'module', plugins: ['jsx']}), {
    VariableDeclarator({node}) {
      if (node.id.name === 'LOWER_PANELS') panels = node.init.elements.map((x) => ({label: words(field(x, 'label').body), icon: words(field(x, 'icon'))}));
      if (node.id.name !== 'spec') return;
      for (const g of field(node.init, 'groups').elements) {
        const items = field(g, 'items'), group = words(field(g, 'label'));
        for (const x of items.type === 'ArrayExpression' ? items.elements.map((i) => ({label: words(field(i, 'label')), icon: words(field(i, 'icon'))})) : panels) found.push({group, ...x, enabled: true, linked: true});
      }
    },
  });
  place('data_engine_manager:debugger', 'Debugger', found);
}

// ---- the program's own list of shared sections and standard actions, and the drawings the icon catalogue does not hold --------------------------------------------------------------
{
  const at = fs.mkdtempSync(path.join(os.tmpdir(), 'status-sections-'));
  try {
    fs.copyFileSync(path.join(UI, 'shell/tibStandardConfig.js'), path.join(at, 'config.mjs'));
    const config = await import(pathToFileURL(path.join(at, 'config.mjs')).href);
    out.sections = config.STANDARD_TIB_SECTIONS.map(({id, title, summary, sectionIcon}) => ({id, title, summary, icon: sectionIcon}));
    out.actions = config.STANDARD_TIB_ACTIONS.map(({id, label, hint, icon, sectionId, slotKind}) => ({id, label, hint, icon, section: sectionId, large: slotKind === 'hero'}));
  } finally { fs.rmSync(at, {recursive: true}); }
  const asked = new Set([...Object.values(out.bars).flat().map((b) => b.icon), ...out.actions.map((a) => a.icon), ...out.sections.map((x) => x.icon)].filter(Boolean));
  const short = (key) => key.replace(/^tib\./, '');
  const {draw: drawOlder} = own('./icons.cjs');
  const older = drawOlder([...asked].filter((key) => !out.drawings[short(key)]).map((key) => (key.includes('.') ? key : `tib.${key}`)));
  out.older = Object.fromEntries(Object.entries(older).map(([key, found]) => [short(key), found.real ? found.svg : '']));
}
process.stdout.write(JSON.stringify(out));
