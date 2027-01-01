import {
  cacheSummary, columnsFromCatalog, connectionRefFor, connectionRowFromEntry, datasourceFromState, emptyDatasourceState,
  stateFromDatasource, triggerLabel,
} from 'sources/cdeadmin_ui/modules/bi_jobs/jobModel';

describe('BI job model', () => {
  it('names a connection by server and database target, never by host or credential', () => {
    expect(connectionRefFor({serverId: 18, databaseTargetId: ''})).toBe('18:main');
    expect(connectionRefFor({serverId: 7, databaseTargetId: 'tgt1'})).toBe('7:tgt1');
    const row = connectionRowFromEntry({serverId: 18, databaseTargetId: '', label: 'pg / sales', engine: 'PostgreSQL'},
      {username: 'sales_ro', db: 'sales'});
    expect(row).toEqual({connection_ref: '18:main', server_id: 18, database_target_id: null, label: 'pg / sales',
      engine: 'PostgreSQL', account_name: 'sales_ro', database_name: 'sales'});
    expect(JSON.stringify(row)).not.toMatch(/password|secret|token/i);
  });

  it('builds the API form of a cached datasource', () => {
    const s = emptyDatasourceState('18:main');
    Object.assign(s, {name: 'orders', objectName: 'service.work_orders', limit: '1000',
      columns: [{name: 'id', type: 'integer', use: true, redacted: false, primaryKey: true},
        {name: 'note', type: 'text', use: false, redacted: false, primaryKey: false}],
      filter: [{column: 'status', op: 'in', value: 'open, scheduled'}, {column: 'closed_at', op: 'is_null', value: ''}],
      sort: [{column: 'id', direction: 'desc'}], policies: 'region_rows, hide_amount'});
    s.cache = {...s.cache, share: 'shareable', retentionDays: '30', maxRows: '5000', onLimit: 'drop_oldest', snapshots: '2',
      method: 'keyed', key: 'id', incremental: 'updated_at', stale: '3600',
      triggers: [{kind: 'interval', seconds: '900'}, {kind: 'event', event: 'ORDERS_CHANGED'}, {kind: 'manual'}]};
    const ds = datasourceFromState(s);
    expect(ds.object).toEqual({kind: 'table', name: 'service.work_orders'});
    expect(ds.columns.map((c) => c.name)).toEqual(['id']);                      // an unused column is left out
    expect(ds.filter).toEqual({all: [{column: 'status', op: 'in', value: ['open', 'scheduled']}, {column: 'closed_at', op: 'is_null'}]});
    expect(ds.sort).toEqual([{column: 'id', direction: 'desc'}]);
    expect(ds.security.policies).toEqual(['region_rows', 'hide_amount']);
    expect(ds.cache.refresh).toEqual({method: 'keyed', key: ['id'], incremental_column: 'updated_at',
      triggers: [{kind: 'interval', seconds: 900}, {kind: 'event', event: 'ORDERS_CHANGED'}, {kind: 'manual'}]});
    expect(ds.cache.max_size).toEqual({rows: 5000, on_limit: 'drop_oldest'});
    expect(ds.cache.history).toEqual({snapshots: 2});
    expect(ds.limit).toBe(1000);
    expect(JSON.stringify(ds)).not.toMatch(/password|secret|token|host/i);
  });

  it('a live datasource has no cache and a local one has no remote connection', () => {
    const live = emptyDatasourceState('c');
    Object.assign(live, {name: 'v', mode: 'live', objectKind: 'view', objectName: 'open_orders'});
    expect(datasourceFromState(live).cache).toBeUndefined();
    const local = emptyDatasourceState('');
    Object.assign(local, {name: 'groups', mode: 'local', writable: true,
      columns: [{name: 'region', type: 'varchar(20)', use: false, redacted: false, primaryKey: true}]});
    const ds = datasourceFromState(local);
    expect(ds.connection_ref).toBeUndefined();
    expect(ds.object).toBeUndefined();
    expect(ds.columns).toEqual([{name: 'region', type: 'varchar(20)', redacted: false, primary_key: true}]);
    expect(ds.writable).toBe(true);
  });

  it('as user carries only the account reference', () => {
    const s = emptyDatasourceState('c');
    Object.assign(s, {name: 'x', objectName: 't', identity: 'as_user', accountRef: ' svc-reporting '});
    const ds = datasourceFromState(s);
    expect(ds.identity).toBe('as_user');
    expect(ds.account_ref).toBe('svc-reporting');
  });

  it('round-trips a saved datasource through the dialog state', () => {
    const saved = {name: 'orders', mode: 'cached', connection_ref: '18:main', object: {kind: 'table', name: 'public.orders'},
      columns: [{name: 'id', type: 'integer', primary_key: true}], filter: {all: [{column: 'a', op: 'gt', value: 5}]},
      sort: [], limit: 10, identity: 'current_user', security: {policies: []}, writable: false,
      cache: {share: 'private', refresh: {method: 'replace', key: [], incremental_column: null, triggers: [{kind: 'manual'}]},
        retention_days: 30, max_size: {rows: 100, on_limit: 'stop'}, history: {snapshots: 1}, failure: {retries: 2, backoff_seconds: 60, alert_after: 2},
        schema_drift: 'adapt', protect: {encrypt: true}}};
    const again = datasourceFromState(stateFromDatasource(saved));
    expect(again.object).toEqual(saved.object);
    expect(again.cache.retention_days).toBe(30);
    expect(again.cache.schema_drift).toBe('adapt');
    expect(again.cache.protect.encrypt).toBe(true);
    expect(again.filter).toEqual({all: [{column: 'a', op: 'gt', value: 5}]});
  });

  it('describes triggers and caches for people', () => {
    expect(triggerLabel({kind: 'interval', seconds: 900})).toBe('every 900 seconds');
    expect(triggerLabel({kind: 'schedule', cron: '0 6 * * 1-5', time_zone: 'America/Toronto'})).toBe('0 6 * * 1-5 (America/Toronto)');
    expect(cacheSummary({mode: 'live'})).toBe('queried on use');
    expect(cacheSummary({mode: 'cached', state: 'current', num_rows: 4})).toBe('current · 4 rows');
    expect(cacheSummary({mode: 'cached', state: 'current', stale: true, num_rows: 4})).toBe('stale · 4 rows');
  });

  it('keeps the user\'s choices when the remote columns are read again', () => {
    const first = columnsFromCatalog([{name: 'a', type: 'int', primary_key: true}, {name: 'b', type: 'text'}]);
    first[1].use = false;
    first[0].redacted = true;
    const next = columnsFromCatalog([{name: 'a', type: 'int', primary_key: true}, {name: 'b', type: 'text'}, {name: 'c', type: 'int'}], first);
    expect(next.map((c) => [c.name, c.use, c.redacted])).toEqual([['a', true, true], ['b', false, false], ['c', true, false]]);
  });
});

describe('BI job navigator tree', () => {
  const {buildNavigatorTree} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const jobs = [{job_id: 'a', name: 'Sales overview', status: 'DRAFT', type: 'private_local'},
    {job_id: 'b', name: 'Regional margins', status: 'WIP', type: 'private_local'}];

  it('lists my jobs, the four types and the jobs under their type', () => {
    const open = buildNavigatorTree(jobs, new Set(['my-jobs', 'type:private_local']));
    expect(open.rows.map((r) => [r.depth, r.label])).toEqual([
      [1, 'My jobs'], [2, 'Private local'], [3, 'Sales overview'], [3, 'Regional margins'],
      [2, 'Private common (beta)'], [2, 'Private shared (beta)'], [2, 'Public common (beta)'],
      [1, 'Collections'], [1, 'Favourites'], [1, 'Recents'], [1, 'Shared with me'], [1, 'Models'], [1, 'Trash']]);
    const leaf = open.rows[2];
    expect(leaf.parent.id).toBe('type:private_local');
    expect(leaf.parent.parent.id).toBe('my-jobs');
    expect(leaf.job.job_id).toBe('a');
    expect(open.rows[1].info_label).toBe('2');
    expect(open.rows[4].disabled).toBe(true);
    expect(open.rows[7].groupId).toBe('collections');
    expect(open.rows[7].disabled).toBeUndefined();                           // the library groups are active since phase 4
    expect(open.rows[11].disabled).toBe(true);                               // Models waits for the Cube connection point
  });

  it('shows a deprecated job as DEPRECATED, not as its approved status', () => {
    const rows = buildNavigatorTree([{job_id: 'x', name: 'Executive KPIs', status: 'APPROVED', type: 'private_local', deprecated: {reason: 'Replaced'}},
      {job_id: 'y', name: 'Executive KPIs', status: 'APPROVED', type: 'private_local', deprecated: null}], new Set(['my-jobs', 'type:private_local'])).rows;
    expect(rows[2].info_label).toBe('DEPRECATED');
    expect(rows[3].info_label).toBe('APPROVED');
  });

  it('hides what a collapsed node contains', () => {
    expect(buildNavigatorTree(jobs, new Set(['my-jobs'])).rows.map((r) => r.label)).toEqual([
      'My jobs', 'Private local', 'Private common (beta)', 'Private shared (beta)', 'Public common (beta)',
      'Collections', 'Favourites', 'Recents', 'Shared with me', 'Models', 'Trash']);
    expect(buildNavigatorTree(jobs, new Set()).rows.map((r) => r.label)).toEqual([
      'My jobs', 'Collections', 'Favourites', 'Recents', 'Shared with me', 'Models', 'Trash']);
  });

  it('shows collections as a tree with their jobs, and favourites, recents, shared jobs and the trash as views over the same jobs', () => {
    const lib = {collections: [{collection_id: 'c1', parent_id: null, name: 'Sales', level: 'manage'},
      {collection_id: 'c2', parent_id: 'c1', name: 'EMEA', level: 'manage'}],
    recents: ['b', 'a'], trashed: [{job_id: 't', name: 'Old', status: 'WIP', type: 'private_local'}]};
    const all = [{...jobs[0], collection_id: 'c2', is_owner: true, level: 'manage'},
      {...jobs[1], bookmarked: true, pinned: true, is_owner: true, level: 'manage'},
      {job_id: 'g', name: 'Granted', status: 'DRAFT', type: 'private_local', is_owner: false, level: 'view'}];
    const open = new Set(['group:collections', 'collection:c1', 'collection:c2', 'group:favourites', 'group:recents', 'group:shared', 'group:trash']);
    const rows = buildNavigatorTree(all, open, lib).rows;
    const labels = rows.filter((r) => r.depth > 1 || r.groupId).map((r) => `${r.depth}:${r.label}`);
    expect(labels).toEqual(['1:Collections', '2:Sales', '3:EMEA', '4:Sales overview', '1:Favourites', '2:Regional margins', '1:Recents',
      '2:Regional margins', '2:Sales overview', '1:Shared with me', '2:Granted', '1:Models', '1:Trash', '2:Old']);
    const granted = rows.find((r) => r.jobId === 'g');
    expect(granted.info_label).toBe('DRAFT · view');                          // a shared job shows the level the user holds
    expect(rows.find((r) => r.jobId === 't').object_type).toBe('trashed_job');
    expect(rows.find((r) => r.id === 'group:collections').info_label).toBe('1');
    // my own jobs by type never list a job someone else shared with me
    const mine = buildNavigatorTree(all, new Set(['my-jobs', 'type:private_local']), lib).rows.filter((r) => r.object_type === 'job' && r.depth === 3);
    expect(mine.map((r) => r.label)).toEqual(['Regional margins', 'Sales overview']);   // pinned first
  });

  it('a type with no jobs has nothing to open', () => {
    const rows = buildNavigatorTree([], new Set(['my-jobs'])).rows;
    expect(rows[1].inode).toBe(false);
  });
});

describe('BI job displays', () => {
  const {displayFromState, stateFromDisplay, CHART_TYPES} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('builds the API form of a display from the dialog state and back', () => {
    const d = displayFromState({name: ' Orders ', title: '', chartType: 'bar', datasource: 'orders', x: 'status', y: ''});
    expect(d).toEqual({id: undefined, name: 'Orders', title: 'Orders', chart_type: 'bar', datasources: ['orders'], mapping: {x: 'status'}});
    const back = stateFromDisplay({id: 'i', name: 'Orders', title: 'T', chart_type: 'line', datasources: ['orders'], mapping: {x: 'a', y: 'b'}});
    expect(back).toEqual({dateGrain: 'auto', id: 'i', name: 'Orders', title: 'T', chartType: 'line', datasource: 'orders', x: 'a', y: 'b', size: '', series: '', click: 'cross_filter', groupBy: '', seriesBy: '', aggFunction: '', aggValue: '', sort: 'none', topN: '', showValues: true, color: '', decimals: '', prefix: '', suffix: '', compact: false, percent: false, yMin: '', yMax: '', goalValue: '', goalLabel: '', stack: 'stacked', legend: true, xTitle: '', yTitle: '', rules: [], redact: [], exportAllowed: false, exportFormats: [], cacheTtl: 300, pageSize: 100});
    expect(stateFromDisplay(null, 'first').datasource).toBe('first');
  });

  it('offers the chart types the server draws', () => {
    expect(CHART_TYPES.map((c) => c.value)).toEqual(expect.arrayContaining(['table', 'bar', 'line', 'pie', 'number']));
  });

  it('carries the grouping into the API form and back', () => {
    const d = displayFromState({name: 'g', chartType: 'bar', datasource: 'orders', x: '', y: '', groupBy: 'status', aggFunction: 'sum', aggValue: 'qty'});
    expect(d.aggregate).toEqual({group_by: 'status', function: 'sum', value: 'qty'});
    expect(displayFromState({name: 'g', chartType: 'bar', datasource: 'orders', groupBy: '', aggFunction: ''}).aggregate).toBeUndefined();
    expect(displayFromState({name: 'g', chartType: 'kpi', datasource: 'orders', groupBy: '', aggFunction: 'count', aggValue: 'qty'}).aggregate).toEqual({function: 'count'});
    expect(stateFromDisplay({name: 'g', aggregate: d.aggregate, datasources: ['orders']})).toMatchObject({groupBy: 'status', aggFunction: 'sum', aggValue: 'qty'});
  });
});

describe('BI job dashboards', () => {
  const {dashboardFromState, stateFromDashboard, filterChoices, dashboardColumns} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('round-trips the designer state and keeps every setting of a filter through a save', () => {
    const saved = {id: 'i', name: 'Ops', title: 'Ops', columns: 2, tabs: [{id: 'main', title: 'Main'}, {id: 'two', title: 'Two'}],
      cards: [{id: 'c1', kind: 'display', display: 'a', tab: 'main', x: 0, y: 0, w: 12, h: 8}, {id: 'c2', kind: 'text', text: 'hi', tab: 'two', x: 0, y: 0, w: 24, h: 3}],
      filters: [{column: 'status', label: 'State', type: 'values', widget: 'multi', default: ['open'], pinned: true, targets: ['a']}],
      links: [{label: 'Docs', href: 'https://example.com'}], auto_refresh: 60};
    const state = stateFromDashboard(saved);
    expect(state).toMatchObject({tabs: saved.tabs, cards: saved.cards, links: saved.links, autoRefresh: 60});
    expect(dashboardFromState(state)).toEqual({...saved, columns: 2});                         // a save changes nothing (QA defect: it overwrote filters)
    expect(dashboardFromState({name: ' Ops ', title: '', tabs: [], cards: [], filters: [], links: [], autoRefresh: 0})).toMatchObject({name: 'Ops', title: 'Ops'});
    expect(stateFromDashboard(null).tabs).toEqual([{id: 'main', title: 'Main'}]);
    expect(stateFromDashboard({name: 'x', filters: [{column: 'c'}]}).filters).toEqual([{column: 'c', label: 'c', type: 'values', widget: 'select'}]);
  });

  it('turns chosen filter values into choice lists, keeping commas in a value and dropping empty ones', () => {
    expect(filterChoices({status: 'open, soon', owner: '  ', team: ['a', ' ', 'b']})).toEqual({status: ['open, soon'], team: ['a', 'b']});
  });

  it('offers the columns of the datasources the chosen displays use', () => {
    const job = {displays: [{name: 'a', datasources: ['x']}, {name: 'b', datasources: ['y']}],
      datasources: [{name: 'x', columns: [{name: 'status'}, {name: 'n'}]}, {name: 'y', columns: [{name: 'status'}, {name: 'owner'}]}]};
    expect(dashboardColumns(job, ['a'])).toEqual(['status', 'n']);
    expect(dashboardColumns(job, ['a', 'b'])).toEqual(['status', 'n', 'owner']);
  });
});

describe('BI job import summary', () => {
  const {summariseImport} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('groups the report by level and counts what would be imported', () => {
    const r = summariseImport({counts: {datasources: 1, displays: 2, dashboards: 1}, report: [
      {level: 'info', kind: 'database', name: 'd', message: 'm'}, {level: 'lost', kind: 'chart', name: 'c', message: 'x'},
      {level: 'lost', kind: 'chart', name: 'c2', message: 'y'}]});
    expect(r.total).toBe(4);
    expect(r.groups.map((g) => [g.level, g.items.length])).toEqual([['lost', 2], ['info', 1]]);
  });

  it('reports an empty result as nothing to import', () => {
    expect(summariseImport({counts: {}, report: []}).total).toBe(0);
    expect(summariseImport(null).groups).toEqual([]);
  });
});

describe('BI job export download', () => {
  const {downloadBundle} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('saves the base64 bundle under its file name and releases the object URL', () => {
    const made = [];
    global.URL.createObjectURL = jest.fn((blob) => { made.push(blob); return 'blob:x'; });
    global.URL.revokeObjectURL = jest.fn();
    const clicked = [];
    const doc = {createElement: () => ({click() { clicked.push(this.download); }, remove() {}}), body: {appendChild: jest.fn()}};
    downloadBundle({content_b64: btoa('PK-bytes'), filename: 'job_export.zip'}, doc);
    expect(clicked).toEqual(['job_export.zip']);
    expect(made[0].size).toBe(8);
    expect(made[0].type).toBe('application/zip');
    downloadBundle({content_b64: btoa('version'), filename: 'job.sbnd', media_type: 'text/plain'}, doc);
    expect(made[1].type).toBe('text/plain');
    expect(global.URL.revokeObjectURL).toHaveBeenCalledWith('blob:x');
  });
});

describe('BI job conversion project choices', () => {
  const {projectChoices} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('reads a list or a wrapped list and prefers the project key', () => {
    expect(projectChoices([{id: 'uuid-1', project_key: 'analytics', name: 'Analytics'}, {id: 'p2', title: 'Two'}, {project_id: 'analytics2', name: 'Analytics BI'}, {}]))
      .toEqual([{value: 'analytics', label: 'Analytics'}, {value: 'p2', label: 'Two'}, {value: 'analytics2', label: 'Analytics BI'}]);
    expect(projectChoices({projects: [{key: 'k'}]})).toEqual([{value: 'k', label: 'k'}]);
    expect(projectChoices(null)).toEqual([]);
  });
});

describe('BI job join builder model', () => {
  const {joinInputs, joinOutputs, joinFromState, stateFromJoin, cacheSummary} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const orders = {name: 'orders', mode: 'cached', columns: [{name: 'region'}, {name: 'amount'}, {name: 'secret', hidden: true}]};
  const targets = {name: 'targets', mode: 'local', columns: [{name: 'region'}, {name: 'target'}]};
  const live = {name: 'lookup', mode: 'live', columns: [{name: 'a'}]};
  const bare = {name: 'bare', mode: 'cached', columns: []};
  const job = {datasources: [orders, targets, live, bare]};

  it('offers only cached or local datasources that list their columns', () => {
    expect(joinInputs(job).map((d) => d.name)).toEqual(['orders', 'targets']);
  });

  it('proposes output columns, skipping hidden ones and prefixing a name used twice', () => {
    expect(joinOutputs(orders, targets).map((o) => o.as)).toEqual(['orders_region', 'amount', 'targets_region', 'target']);
    expect(joinOutputs(orders, null).map((o) => o.column)).toEqual(['region', 'amount']);
  });

  it('builds the datasource definition from complete conditions and chosen outputs only', () => {
    const s = {...stateFromJoin(null, job), name: ' orders_vs_targets ', pairs: [{left: 'region', right: 'region'}, {left: '', right: ''}]};
    s.outputs = s.outputs.map((o) => ({...o, on: o.column !== 'amount'}));
    const def = joinFromState(s);
    expect(def.mode).toBe('joined');
    expect(def.name).toBe('orders_vs_targets');
    expect(def.derived.joins).toEqual([{source: 'targets', type: 'left', cardinality: 'undeclared',
      on: [{left: {source: 'orders', column: 'region'}, right: {source: 'targets', column: 'region'}}]}]);
    expect(def.derived.select.map((c) => c.as)).toEqual(['orders_region', 'targets_region', 'target']);
  });

  it('reads a saved join back into the dialog state', () => {
    const def = joinFromState({...stateFromJoin(null, job), name: 'j', pairs: [{left: 'region', right: 'region'}], type: 'inner', cardinality: 'many_to_one'});
    const back = stateFromJoin({...def, derived: {...def.derived, inputs: ['orders', 'targets']}}, job);
    expect(back).toMatchObject({name: 'j', left: 'orders', right: 'targets', type: 'inner', cardinality: 'many_to_one', pairs: [{left: 'region', right: 'region'}]});
    expect(back.outputs.every((o) => o.on)).toBe(true);
  });

  it('summarises a joined datasource by the state of its inputs', () => {
    expect(cacheSummary({mode: 'joined', inputs: [{name: 'a', state: 'current'}, {name: 'b', state: 'current'}]})).toMatch(/inputs current/);
    expect(cacheSummary({mode: 'joined', inputs: [{name: 'a', state: 'current'}, {name: 'b', state: 'current', stale: true}]})).toMatch(/b: stale/);
  });
});

describe('BI dashboard interaction', () => {
  const {NO_INTERACTION, applyMarkClick, removeCrossFilter, filtersFor, selectedMarkFor, crossFilterChips, displayFromState, stateFromDisplay} =
    require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const a = {name: 'By status'};
  const b = {name: 'Orders', click: 'highlight'};
  const none = {name: 'Total', click: 'none'};

  it('cross-filters by default, and a second click on the same mark takes the filter off', () => {
    let st = applyMarkClick(NO_INTERACTION, {display: a, column: 'status', value: 'open'});
    expect(crossFilterChips(st)).toEqual([{column: 'status', value: 'open', source: 'By status', text: 'status = open'}]);
    st = applyMarkClick(st, {display: a, column: 'status', value: 'closed'});
    expect(st.cross.status.value).toBe('closed');
    expect(applyMarkClick(st, {display: a, column: 'status', value: 'closed'}).cross).toEqual({});
  });

  it('draws every other card with the cross filter but not the card that made it', () => {
    const st = applyMarkClick(NO_INTERACTION, {display: a, column: 'status', value: 'open'});
    expect(filtersFor('Orders', {technician: ['Ada']}, st)).toEqual({technician: ['Ada'], status: ['open']});
    expect(filtersFor('By status', {technician: ['Ada']}, st)).toEqual({technician: ['Ada']});
    expect(selectedMarkFor(a, st)).toBe('open');
    expect(selectedMarkFor(b, st)).toBe('');
  });

  it('only highlights, or does nothing, when the display says so', () => {
    const st = applyMarkClick(NO_INTERACTION, {display: b, column: 'technician', value: 'Ada'});
    expect(st.cross).toEqual({});
    expect(selectedMarkFor(b, st)).toBe('Ada');
    expect(selectedMarkFor(b, applyMarkClick(st, {display: b, column: 'technician', value: 'Ada'}))).toBe('');
    expect(applyMarkClick(NO_INTERACTION, {display: none, column: 'x', value: 'y'})).toBe(NO_INTERACTION);
  });

  it('removes one chip and keeps the rest', () => {
    let st = applyMarkClick(NO_INTERACTION, {display: a, column: 'status', value: 'open'});
    st = applyMarkClick(st, {display: a, column: 'technician', value: 'Ada'});
    expect(Object.keys(removeCrossFilter(st, 'status').cross)).toEqual(['technician']);
  });

  it('keeps the click setting in the display form only when it is not the default', () => {
    expect(displayFromState({name: 'x', chartType: 'bar', datasource: 'o', click: 'cross_filter'}).click).toBeUndefined();
    expect(displayFromState({name: 'x', chartType: 'bar', datasource: 'o', click: 'none'}).click).toBe('none');
    expect(stateFromDisplay({name: 'x', click: 'highlight', datasources: ['o']}).click).toBe('highlight');
    expect(stateFromDisplay({name: 'x', datasources: ['o']}).click).toBe('cross_filter');
  });
});

describe('BI drill-through context', () => {
  const {NO_INTERACTION, applyMarkClick, drillFilters} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const a = {name: 'By technician'};
  const hl = {name: 'Orders', click: 'highlight'};

  it('carries the dashboard choices and every cross filter, including the card own selection', () => {
    const st = applyMarkClick(applyMarkClick(NO_INTERACTION, {display: a, column: 'technician', value: 'Ada'}), {display: {name: 'By status'}, column: 'status', value: 'open'});
    expect(drillFilters(a, {region: ['EU']}, st, 'technician')).toEqual({region: ['EU'], technician: ['Ada'], status: ['open']});
  });

  it('adds the mark a highlight-only card has selected, on the column its marks stand for', () => {
    const st = applyMarkClick(NO_INTERACTION, {display: hl, column: 'technician', value: 'Grace'});
    expect(drillFilters(hl, {}, st, 'technician')).toEqual({technician: ['Grace']});
    expect(drillFilters(hl, {}, st, null)).toEqual({});
  });

  it('is the dashboard context alone when nothing is selected', () => {
    expect(drillFilters(a, {region: ['EU']}, NO_INTERACTION, 'technician')).toEqual({region: ['EU']});
  });
});

describe('BI job approval text', () => {
  const {approvalText} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('names who approved a job and the day, only for an approved job with a record', () => {
    expect(approvalText({status: 'APPROVED', approval: {by: 'dalton', at: '2026-12-01T10:00:00'}})).toBe('approved by dalton on 2026-12-01');
    expect(approvalText({status: 'APPROVED', approval: null})).toBe('');
    expect(approvalText({status: 'PENDING', approval: {by: 'x', at: '2026-12-01T10:00:00'}})).toBe('');
    expect(approvalText(null)).toBe('');
  });
});

describe('BI job Git dialogs model', () => {
  const {gitStateFromSettings, gitSettingsFromState, commitLine} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('shows the defaults for settings that were never stored and keeps what was', () => {
    expect(gitStateFromSettings(null)).toEqual({enabled: false, repository: '', branch: 'main', directory: 'jobs', commitOnStatus: true, remote: ''});
    expect(gitStateFromSettings({enabled: true, repository: '/r', directory: '', commit_on_status: false}))
      .toEqual({enabled: true, repository: '/r', branch: 'main', directory: '', commitOnStatus: false, remote: ''});
  });

  it('sends every setting, trimmed, and falls back to main for an empty branch', () => {
    expect(gitSettingsFromState({enabled: true, repository: ' /r ', branch: ' ', directory: ' bi ', commitOnStatus: true}))
      .toEqual({enabled: true, repository: '/r', branch: 'main', directory: 'bi', commit_on_status: true, remote: ''});
  });

  it('turns a commit into one history line', () => {
    expect(commitLine({commit: 'abcdef0123456789', at: '2026-12-02T10:00:00+00:00', status: 'APPROVED', revision: '2', approved_by: 'dalton', author: 'dalton', subject: 's'}))
      .toEqual({short: 'abcdef01', day: '2026-12-02', status: 'APPROVED', revision: '2', approvedBy: 'dalton', author: 'dalton', subject: 's'});
    expect(commitLine({}).short).toBe('');
  });
});

describe('BI job Git problem after a status change', () => {
  const {gitProblem} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('says so when the commit after a status change failed, and is silent otherwise', () => {
    expect(gitProblem({git: {state: 'failed', error: 'x is not a Git repository'}})).toMatch(/history in Git was not updated: x is not a Git repository/);
    expect(gitProblem({git: {state: 'committed'}})).toBe('');
    expect(gitProblem({git: null})).toBe('');
    expect(gitProblem(null)).toBe('');
  });
});

describe('BI job Git remote model', () => {
  const {gitStateFromSettings, gitSettingsFromState, syncNote, remoteHost} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('carries the remote through the settings form, trimmed, and shows none by default', () => {
    expect(gitStateFromSettings(null).remote).toBe('');
    expect(gitStateFromSettings({remote: 'https://h.example.com/a.git'}).remote).toBe('https://h.example.com/a.git');
    expect(gitSettingsFromState({enabled: true, repository: '/r', branch: 'main', directory: 'jobs', commitOnStatus: true, remote: ' https://h.example.com/a.git '}).remote)
      .toBe('https://h.example.com/a.git');
  });

  it('says what a pull or a push did', () => {
    expect(syncNote('pull', {state: 'updated'})).toMatch(/Brought up to date/);
    expect(syncNote('pull', {state: 'current'})).toMatch(/Already up to date/);
    expect(syncNote('push', {state: 'pushed'})).toMatch(/Sent to the remote/);
    expect(syncNote('push', {state: 'current'})).toMatch(/Nothing new to send/);
  });

  it('suggests the host of an https remote and nothing for a folder', () => {
    expect(remoteHost('https://Git.Example.com:8443/team/jobs.git')).toBe('git.example.com');
    expect(remoteHost('/srv/repos/jobs.git')).toBe('');
    expect(remoteHost('')).toBe('');
  });
});

describe('BI job project attachment model', () => {
  const {attachableProjects, projectText} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const list = [{project_id: 'sales', name: 'Regional Sales', access: 'editor'}, {project_id: 'ro', name: 'Read only', access: 'viewer'},
    {project_id: 'mine', name: 'Mine', access: 'owner'}, {project_id: 'lead', name: 'Lead', access: 'manager'}, {name: 'No key', access: 'owner'}, {project_id: 'x'}];

  it('offers only the projects the user may add to', () => {
    expect(attachableProjects(list).map((p) => p.value)).toEqual(['sales', 'mine', 'lead']);
    expect(attachableProjects({projects: list}).length).toBe(3);
    expect(attachableProjects(null)).toEqual([]);
  });

  it('names the project in the status line, by its name when known', () => {
    const known = [{value: 'sales', label: 'Regional Sales'}];
    expect(projectText({project_ref: 'sales'}, known)).toBe('project Regional Sales');
    expect(projectText({project_ref: 'gone'}, known)).toBe('project gone');
    expect(projectText({project_ref: null}, known)).toBe('');
    expect(projectText(null)).toBe('');
  });
});

describe('BI display options form', () => {
  const {optionsFromState, optionsToState, displayFromState, stateFromDisplay} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('stores nothing for the defaults', () => {
    expect(optionsFromState(optionsToState(undefined))).toEqual({});
    expect(displayFromState({name: 'x', chartType: 'bar', datasource: 'o', ...optionsToState(undefined)}).options).toBeUndefined();
  });

  it('builds the typed options from what the user set, as numbers where they are numbers', () => {
    const state = {...optionsToState(undefined), sort: 'value_desc', topN: '5', color: ' #112233 ', showValues: false, decimals: '0', prefix: '$', compact: true};
    expect(optionsFromState(state)).toEqual({sort: 'value_desc', top_n: 5, show_values: false, color: '#112233', number_format: {decimals: 0, prefix: '$', compact: true}});
  });

  it('shows zero decimals as a choice, not as unset', () => {
    expect(optionsFromState({...optionsToState(undefined), decimals: 0}).number_format).toEqual({decimals: 0});
    expect(optionsFromState({...optionsToState(undefined), decimals: ''}).number_format).toBeUndefined();
  });

  it('round-trips through the display form', () => {
    const display = {name: 'x', datasources: ['o'], chart_type: 'bar', options: {sort: 'label_asc', top_n: 3, number_format: {decimals: 2, suffix: ' %', percent: true}}};
    const state = stateFromDisplay(display);
    expect(state).toMatchObject({sort: 'label_asc', topN: 3, decimals: 2, suffix: ' %', percent: true, showValues: true, compact: false});
    expect(displayFromState(state).options).toEqual(display.options);
  });
});


describe('BI table conditional formatting form', () => {
  const {newRule, ruleNeeds, ruleColumns, rulesFromState, optionsFromState, optionsToState, displayFromState, stateFromDisplay} =
    require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const rule = (over) => ({...newRule(), column: 'priority', ...over});

  it('sends numbers as numbers and leaves out a rule that is not complete yet', () => {
    expect(rulesFromState([rule({operator: '>', value: '100'})])).toEqual([{column: 'priority', operator: '>', color: '#fde68a', value: 100}]);
    expect(rulesFromState([rule({operator: 'between', value: '1', value2: '9', row: true})])).toEqual([{column: 'priority', operator: 'between', color: '#fde68a', value: 1, value2: 9, row: true}]);
    expect(rulesFromState([rule({operator: 'contains', value: 'open'}), rule({operator: 'is_empty'})]).map((r) => r.value)).toEqual(['open', undefined]);
    for (const incomplete of [rule({column: ''}), rule({color: ''}), rule({value: ''}), rule({value: 'abc'}), rule({operator: 'between', value: '1', value2: ''}), rule({operator: 'contains', value: ' '})]) {
      expect(rulesFromState([incomplete])).toEqual([]);
    }
  });

  it('knows which operators take a value, and a second one', () => {
    expect(ruleNeeds('>')).toEqual({value: true, value2: false});
    expect(ruleNeeds('between')).toEqual({value: true, value2: true});
    expect(ruleNeeds('is_empty')).toEqual({value: false, value2: false});
  });

  it('offers the columns the table shows: its own, or for a summary the grouping column and the measure', () => {
    const ds = {columns: [{name: 'technician'}, {name: 'priority'}]};
    expect(ruleColumns({aggFunction: ''}, ds)).toEqual(['technician', 'priority']);
    expect(ruleColumns({aggFunction: 'sum', aggValue: 'priority', groupBy: 'technician'}, ds)).toEqual(['technician', 'sum_priority']);
    expect(ruleColumns({aggFunction: 'count', groupBy: ''}, ds)).toEqual(['count']);
  });

  it('round-trips through the display form, keeping zero and text values', () => {
    const display = {name: 't', datasources: ['o'], chart_type: 'table', options: {conditional_formatting: [
      {column: 'priority', operator: '>=', value: 0, color: '#ffcc00'}, {column: 'status', operator: 'contains', value: 'open', color: '#00ff00', row: true}]}};
    const state = stateFromDisplay(display);
    expect(state.rules).toEqual([{column: 'priority', operator: '>=', value: '0', value2: '', color: '#ffcc00', row: false},
      {column: 'status', operator: 'contains', value: 'open', value2: '', color: '#00ff00', row: true}]);
    expect(displayFromState(state).options).toEqual(display.options);
    expect(optionsFromState(optionsToState(undefined))).toEqual({});
  });
});

describe('BI axis title form', () => {
  const {optionsFromState, optionsToState} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  it('round-trips and leaves empty titles out', () => {
    expect(optionsFromState({...optionsToState({x_title: ' Tech ', y_title: 'Orders'})})).toEqual({x_title: 'Tech', y_title: 'Orders'});
    expect(optionsFromState({...optionsToState({}), xTitle: '  '})).toEqual({});
  });
});

describe('BI scale and goal form', () => {
  const {optionsFromState, optionsToState} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  it('round-trips a scale and a goal, keeping zero', () => {
    const o = {y_min: 0, y_max: 100, goal: {value: 75, label: 'Target'}};
    expect(optionsFromState(optionsToState(o))).toEqual(o);
    expect(optionsFromState({...optionsToState({}), yMin: 'x', goalValue: ' '})).toEqual({});
  });
});

describe('BI series form', () => {
  const {displayFromState, stateFromDisplay, optionsFromState, optionsToState} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  it('sends the series column only with a grouping, and keeps non-default stack and legend only', () => {
    const base = stateFromDisplay({name: 'd', datasources: ['o'], chart_type: 'bar', aggregate: {group_by: 'tech', series_by: 'status', function: 'count'}, options: {stack: 'grouped', legend: false}});
    expect(base.seriesBy).toBe('status');
    expect(displayFromState(base).aggregate).toEqual({group_by: 'tech', series_by: 'status', function: 'count'});
    expect(displayFromState(base).options).toEqual({stack: 'grouped', legend: false});
    expect(displayFromState({...base, groupBy: ''}).aggregate.series_by).toBeUndefined();
    expect(optionsFromState(optionsToState({}))).toEqual({});
  });
});

describe('BI project Git settings form', () => {
  const {projectGitState, projectGitSettings} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  const info = {project: {branch: 'release', enabled: false}, override: {branch: 'locked'}, effective: {enabled: false, repository: '', branch: 'locked', directory: 'jobs', commit_on_status: true, remote: ''}};

  it('shows a key as inheriting unless the scope sets it, with the value in force beside it', () => {
    const p = projectGitState(info, 'project');
    expect(p.branch).toEqual({inherit: false, value: 'release'});
    expect(p.enabled).toEqual({inherit: false, value: false});
    expect(p.directory).toEqual({inherit: true, value: 'jobs'});
    expect(p.commit_on_status).toEqual({inherit: true, value: true});
    expect(projectGitState(info, 'project_override').branch).toEqual({inherit: false, value: 'locked'});
    expect(projectGitState(info, 'project_override').enabled.inherit).toBe(true);
    expect(projectGitState(null, 'project').repository).toEqual({inherit: true, value: ''});
  });

  it('saves only the keys that do not inherit, typed, so the rest follow the scope below', () => {
    const state = projectGitState(info, 'project');
    state.directory = {inherit: false, value: ' bi/ '};
    state.branch = {inherit: true, value: 'release'};
    expect(projectGitSettings(state)).toEqual({enabled: false, directory: 'bi/'});
    expect(projectGitSettings(projectGitState(null, 'project'))).toEqual({});
  });

  it('builds the API form of a query datasource, run on the connection or locally over the caches', () => {
    const model = {query: {selects: [{from: {source: {relation: ['sales']}}}]}};
    const remote = emptyDatasourceState('18:main');
    Object.assign(remote, {name: 'top_sales', objectKind: 'query', queryModel: model, limit: '50'});
    expect(datasourceFromState(remote)).toMatchObject({mode: 'cached', connection_ref: '18:main', run: 'remote', limit: 50,
      object: {kind: 'query', name: 'top_sales', model}});
    const local = {...emptyDatasourceState(''), name: 'ranked', objectKind: 'query', queryModel: model, queryRun: 'local',
      queryInputs: ['sales'], limit: '50', filter: [{column: 'a', op: 'eq', value: '1'}]};
    const ds = datasourceFromState(local);
    expect(ds).toMatchObject({mode: 'live', connection_ref: '', run: 'local', inputs: ['sales'], object: {kind: 'query', model}});
    expect(ds).not.toHaveProperty('limit');
    expect(ds).not.toHaveProperty('filter');
    expect(stateFromDatasource({...ds, columns: []})).toMatchObject({objectKind: 'query', queryRun: 'local',
      queryInputs: ['sales'], queryModel: model});
    expect(JSON.stringify(ds)).not.toMatch(/password|secret|token/i);
  });
});
