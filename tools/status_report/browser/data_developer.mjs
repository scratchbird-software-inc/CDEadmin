/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Data Developer, used on two SQLite databases. The controls named here are the ids in tools/status_report/records/data_developer/.
export const engine = 'SQLite';
export const databases = ['development.sqlite', 'staging.sqlite'];
const run = Date.now().toString(36);
const pause = (p, ms) => p.waitForTimeout(ms);
const escaped = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const button = (p, name) => p.locator('button:visible', {hasText: new RegExp(`^${escaped(name)}$`)}).last();
const press = async (p, name, ms = 1500) => { await button(p, name).click(); await pause(p, ms); };
const says = (p, text) => p.getByText(text).first().waitFor();

async function area(p, name) {
  await p.getByRole('tab', {name: 'Data Developer'}).first().click();
  // Leave the page first, so every flow starts from an empty form.
  for (const step of [name === 'Compare' ? 'Environments' : 'Compare', name]) {
    const row = await p.evaluateHandle((n) => [...document.querySelectorAll('*')].filter((e) => { const b = e.getBoundingClientRect(); return !e.children.length && e.textContent.trim() === n && e.offsetParent && b.x > 64 && b.x < 200; }).at(-1), step);
    await row.asElement().scrollIntoViewIfNeeded();
    await row.asElement().click();
    await pause(p, 700);
  }
}

/** Choose from a list by a piece of the choice's text; gives the full text, which is also the name that has to be typed to confirm. */
async function choose(p, list, wanted) {
  await p.getByRole('combobox', {name: list, exact: true}).last().click();
  const option = p.locator('[role=option]:visible').filter({hasText: wanted}).first();
  const text = (await option.innerText()).split('\n')[0];
  await option.click();
  await pause(p, 700);
  return text;
}

const DEV = 'development.sqlite', STAGING = 'staging.sqlite';

export async function prepare(p) {
  await p.getByLabel('Open Data Navigator').first().click();
  await pause(p, 3000);
  const row = (name) => p.locator('.file-entry', {hasText: name}).first();
  const toggle = async (name) => {
    await row(name).waitFor();
    const box = await row(name).boundingBox(), depth = Number((await row(name).getAttribute('class')).match(/depth-(\d+)/)[1]);
    await p.mouse.click(59 + 20 * depth, box.y + 15);
    await pause(p, 2500);
  };
  if (!await row('SQLite').count()) await toggle('Connectors');
  for (const [server, database] of [['Staging (sqlite)', STAGING], ['Development (sqlite)', DEV]]) {
    if (!await row(server).count()) await toggle('SQLite');
    if (!await row(database).count()) await toggle(server);
    // Finding 136: a branch the program opened by itself is not offered to the tools, so it is closed and opened by hand.
    const opened = () => p.locator('.file-entry').evaluateAll((rows, name) => {
      const depth = (r) => Number((r?.className.match(/depth-(\d+)/) || [0, 0])[1]), at = rows.findIndex((r) => r.innerText.trim().startsWith(name));
      return at >= 0 && depth(rows[at + 1]) > depth(rows[at]);
    }, database);
    if (await opened()) await toggle(database);
    for (let tries = 0; tries < 4 && !await opened(); tries++) await toggle(database);
  }
  await p.getByLabel('Open Data Developer').first().click();
  await pause(p, 2000);
  if (!await p.getByText('SURFACES').count()) await p.getByLabel('Toggle Left Side Drawer').first().click();
  await pause(p, 1000);
  await area(p, 'Move data');
  await p.getByRole('combobox', {name: 'Database', exact: true}).last().click();
  const offered = await p.locator('[role=option]:visible').allInnerTexts();
  await p.keyboard.press('Escape');
  for (const name of databases) if (!offered.some((o) => o.includes(name))) throw Error(`${name} is not offered to the tools`);
}

async function repository(p, name) {
  await area(p, 'Source control');
  await p.getByLabel('New repository').fill(name);
  await press(p, 'Create repository', 2000);
  await choose(p, 'Database', DEV);
  await p.getByLabel('Message', {exact: true}).fill('Structure');
  await press(p, 'Write and commit', 2500);
}

export const flows = {
  import: {
    controls: ['move-move-import', 'move-format-csv', 'mapping-mapping-auto-map', 'mapping-mapping-skipped-rows', 'preview-preview-what-will-change'],
    async run(p, {sql, shot, equal}) {
      await area(p, 'Move data');
      const name = await choose(p, 'Database', DEV);
      await p.getByLabel('Table').last().fill('customers');
      const [chooser] = await Promise.all([p.waitForEvent('filechooser'), button(p, 'Choose a file').click()]);
      await chooser.setFiles({name: 'import.csv', mimeType: 'text/csv', buffer: Buffer.from('customer_id,name,city,region\n901,Review One,Ottawa,East\n902,Review Two,Paris,West\nbad,Not a number,Rome,South\n')});
      await press(p, 'Read and preview');
      await says(p, '2 of 3 row(s) would be written. 1 would be rejected.');
      await shot('data-developer-move-data.png');
      equal(sql(DEV, 'select count(*) from customers where customer_id > 900'), [[0]], 'rows written by the preview');
      await p.getByText('Skip the rejected rows and write the rest').click();
      await p.getByLabel('Type the name of the database to confirm').fill(name);
      await press(p, 'Write the rows');
      equal(sql(DEV, 'select customer_id, city from customers where customer_id > 900 order by 1'), [[901, 'Ottawa'], [902, 'Paris']], 'imported rows');
    },
  },
  export: {
    controls: ['move-move-export', 'move-format-csv'],
    async run(p, {sql, equal}) {
      await area(p, 'Move data');
      await press(p, 'Export', 400);
      await choose(p, 'Database', DEV);
      await press(p, 'List the tables');
      await p.getByText('customers (4 columns)').click();
      const [answer] = await Promise.all([p.waitForResponse((r) => r.url().endsWith('/move/export')), button(p, 'Export').click()]);
      const lines = Buffer.from((await answer.json()).data.content, 'base64').toString().trim().split(/\r?\n/);
      equal(lines.length - 1, sql(DEV, 'select count(*) from customers')[0][0], 'exported rows');
      equal(lines[0], 'customer_id,name,city,region', 'header');
    },
  },
  transfer: {
    controls: ['move-move-transfer'],
    async run(p, {sql, equal}) {
      sql(DEV, "create table review_parts(part_id integer primary key, title varchar(40) not null, price numeric(8,2)); insert into review_parts values (1,'Bolt',1.25),(2,'Nut',null),(3,'Écrou',0.1)");
      await area(p, 'Move data');
      await press(p, 'Transfer', 400);
      await choose(p, 'From database', DEV);
      const name = await choose(p, 'To database', STAGING);
      await press(p, 'List the source tables');
      await p.getByText('review_parts (3 columns)').click();
      await press(p, 'Plan the transfer');
      await p.getByLabel('Type the name of the target database to confirm').fill(name);
      await press(p, 'Transfer');
      equal(sql(STAGING, 'select * from review_parts order by 1'), sql(DEV, 'select * from review_parts order by 1'), 'transferred rows');
    },
  },
  masked_copy: {
    controls: ['create-create-masked-copy', 'rules-rules-suggest', 'rules-rules-preview', 'report-report-verification'],
    async run(p, {sql, shot, equal}) {
      sql(STAGING, 'create table customers_masked(customer_id integer primary key, name varchar(120) not null, city varchar(80), region varchar(40))');
      await area(p, 'Masked copy');
      await choose(p, 'Source', DEV);
      await press(p, 'Load tables');
      await p.getByText('customers', {exact: true}).last().click();
      await choose(p, 'Target', STAGING);
      await press(p, 'Propose rules');
      await shot('data-developer-masked-copy.png');
      await press(p, 'Accept all', 400);
      await p.getByLabel('Target name of customers').fill('customers_masked');
      await press(p, 'Check');
      await says(p, /The check passed/);
      await press(p, 'Copy now', 2000);
      const from = sql(DEV, 'select customer_id, name, city from customers order by 1'), to = sql(STAGING, 'select customer_id, name, city from customers_masked order by 1');
      equal(to.map((r) => [r[0], r[2]]), from.map((r) => [r[0], r[2]]), 'columns kept');
      equal(to.some((r) => from.some((f) => f[1] === r[1])), false, 'a name was copied as it is');
    },
  },
  pipeline: {
    controls: ['pipeline-pipeline-run', 'pipeline-run-run-history', 'pipeline-run-lineage', 'pipeline-runs-lineage', 'pipeline-nodes-add-node', 'pipeline-nodes-preview', 'nodes-sources-database'],
    async run(p, {sql, shot, equal}) {
      sql(STAGING, 'delete from bi_products');
      await area(p, 'Pipelines');
      await p.getByLabel('Name of the pipeline').fill(`Review ${run}`);
      await choose(p, 'Read from', DEV);
      await choose(p, 'Read from: table', 'bi_products');
      await choose(p, 'Add a step', /^Sort/);
      await p.getByLabel('Sort by column').fill('list_price');
      const name = await choose(p, 'Write to', STAGING);
      await choose(p, 'Write to: table', 'bi_products');
      await choose(p, 'Rows already in the target', /^Replace/);
      await press(p, 'Preview');
      await says(p, /7 rows read, 7 would be written/);
      await shot('data-developer-pipelines.png');
      equal(sql(STAGING, 'select count(*) from bi_products'), [[0]], 'rows written by the preview');
      await press(p, 'Save the pipeline');
      await p.getByLabel(/Type the name of the target/).first().fill(name);
      await p.getByText('I know this replaces every row of the target table').click();
      await press(p, 'Run the pipeline', 2000);
      equal(sql(STAGING, 'select * from bi_products order by 1'), sql(DEV, 'select * from bi_products order by 1'), 'rows written');
      await says(p, /7 written/);
    },
  },
  capture: {
    controls: ['cdc-capture-new-capture', 'cdc-capture-capture-now', 'cdc-method-compare-snapshots', 'cdc-targets-add-target'],
    async run(p, {sql, shot, equal}) {
      const all = 'select customer_id, name, city, region from customers order by 1';
      sql(DEV, "insert into customers values (901,'Review One','Ottawa','East'),(902,'Review Two','Paris','West')");
      sql(STAGING, "insert into customers(customer_id,name,city,region) values (901,'Review One','Ottawa','East'),(902,'Review Two','Paris','West')");
      await area(p, 'Change capture');
      await p.getByLabel('Name of the flow').fill(`Review ${run}`);
      await choose(p, 'Watch', DEV);
      await choose(p, 'Watch: table', 'customers');
      await p.getByLabel('Key columns, separated by commas').fill('customer_id');
      const name = await choose(p, 'Deliver to (optional)', STAGING);
      await choose(p, 'Deliver to (optional): table', 'customers');
      await press(p, 'Save the flow');
      await press(p, 'Take the baseline');
      sql(DEV, "update customers set city='Kingston' where customer_id=901; delete from customers where customer_id=902; insert into customers values (903,'Review Three','Quebec','QC')");
      await p.getByLabel(/Type the name of the sink/).first().fill(name);
      await press(p, 'Capture now', 2000);
      await says(p, '3 changes found, delivery: delivered.');
      await shot('data-developer-change-capture.png');
      equal(sql(STAGING, all), sql(DEV, all), 'delivered rows');
    },
  },
  source_control: {
    controls: ['source-commit-commit', 'source-branch-branch', 'source-branch-tag', 'source-structure-save-structure', 'source-structure-compare-to-files', 'history-log-history', 'compare-sides-live-to-files'],
    async run(p, {shot}) {
      await repository(p, `git-${run}`);
      await says(p, /no uncommitted changes/);
      await p.getByLabel('Tag the last commit').fill('v1');
      await press(p, 'Tag');
      await p.getByLabel('New branch').fill('work');
      await press(p, 'Create branch');
      await choose(p, 'Database', STAGING);
      await press(p, 'Compare the files with this database', 2000);
      await says(p, /The database differs from the files/);
      await says(p, /tag: v1/);
      await p.getByText('The structure of a database as files').first().scrollIntoViewIfNeeded();
      await shot('data-developer-source-control.png');
    },
  },
  deploy: {
    controls: ['deploy-deploy-deploy', 'deploy-deploy-re-plan', 'deploy-plan-change-plan', 'deploy-record-receipt', 'safeguards-checks-drift-check', 'migration-migration-generate'],
    async run(p, {sql, shot, equal}) {
      sql(DEV, 'create table review_deploy(id integer primary key, note varchar(50))');
      sql(STAGING, 'alter table customers drop column loyalty');
      await repository(p, `deploy-${run}`);
      const name = await choose(p, 'Database', STAGING);
      await p.getByLabel('Migration name').fill('add review deploy');
      await press(p, 'Preview the migration', 2000);
      await says(p, /1 to create, 0 to review/);
      await p.getByLabel('Type the name of the database to confirm').first().fill(name);
      await press(p, 'Deploy', 2500);
      const result = p.getByText(/^1\. .*: applied/).last();
      await result.scrollIntoViewIfNeeded();
      await shot('data-developer-deploy.png');
      equal(sql(STAGING, "select count(*) from sqlite_master where name='review_deploy'"), [[1]], 'the new table');
      equal(sql(STAGING, "select count(*) from sqlite_master where name='review_notes'"), [[1]], 'a table whose removal was not chosen');
    },
  },
  migration: {
    controls: ['migration-migration-run-pending', 'migration-record-applied-record', 'drift-drift-drift-check', 'plan-plan-export-migration'],
    async run(p, {sql, shot, equal}) {
      sql(DEV, 'create table review_migrate(id integer primary key, note varchar(50))');
      sql(STAGING, 'alter table customers drop column loyalty; drop table review_notes');
      await repository(p, `migrate-${run}`);
      const name = await choose(p, 'Database', STAGING);
      await p.getByLabel('Migration name').fill('add review migrate');
      await press(p, 'Preview the migration', 2000);
      await press(p, 'Write and commit the migration', 2000);
      await press(p, 'Check the database against the scripts');
      await p.getByLabel('Type the name of the database to confirm the run').fill(name);
      await press(p, 'Run script 0001', 2500);
      equal(sql(STAGING, "select count(*) from sqlite_master where name='review_migrate'"), [[1]], 'the new table');
      equal(sql(STAGING, 'select count(*) from robin_migrations'), [[1]], 'the record of the run');
      await press(p, 'Check the structure against the recorded migrations', 2000);
      await says(p, 'The structure matches what the recorded migrations left');
      await p.getByText('Run migrations and the record').scrollIntoViewIfNeeded();
      await shot('data-developer-migrations.png');
    },
  },
  schedule: {
    controls: ['pipeline-schedule-schedule', 'pipeline-schedule-authorise-per-server'],
    async run(p) {
      await area(p, 'Pipelines');
      await p.getByLabel('Name of the pipeline').fill(`Schedule ${run}`);
      await choose(p, 'Read from', DEV);
      await choose(p, 'Read from: table', 'bi_products');
      const name = await choose(p, 'Write to', STAGING);
      await choose(p, 'Write to: table', 'bi_products');
      await choose(p, 'Rows already in the target', /^Replace/);
      await press(p, 'Save the pipeline');
      await p.getByLabel('Cron expression (five fields)').fill('*/5 * * * *');
      await p.getByLabel(/^Authorise for/).fill('1');
      await p.getByText('I know every run replaces every row of the target table').click();
      await p.getByLabel(/Type the name of the target/).last().fill(name);
      const [answer] = await Promise.all([p.waitForResponse((r) => r.url().includes('/schedule/authorize')), button(p, 'Authorise and schedule').click()]);
      if (!answer.ok()) throw Error((await answer.json()).errormsg);
    },
  },
};
