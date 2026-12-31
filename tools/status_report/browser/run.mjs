/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Uses the running program the way a person does, and checks the outcome in the database, not only on the screen. Each flow names the controls it proves. Writes
// {date, engine, flows: {name: {result, controls, error?}}} and photographs the screens the records name.
//
//   SR_APP_URL=... SR_FIXTURES=... node tools/status_report/browser/run.mjs MODULE OUT.json SCREENS_DIR [FLOW ...]
//
// SR_FIXTURES holds the sample databases the program was registered with, and beside each a `<name>.baseline` it is put back to before every flow.
// Use a copy of the program made for this: the flows write to its sample databases.
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {DatabaseSync} from 'node:sqlite';

const [, , module, out, screens, ...only] = process.argv;
const HERE = path.dirname(new URL(import.meta.url).pathname);
const fixtures = process.env.SR_FIXTURES;
const {chromium} = createRequire(path.join(process.env.SR_PLAYWRIGHT || path.resolve(HERE, '../../../web'), 'package.json'))('playwright');
const {engine, databases, flows, prepare} = await import(pathToFileURL(path.join(HERE, `${module}.mjs`)).href);

const reset = () => databases.forEach((name) => {
  const base = new DatabaseSync(path.join(fixtures, `${name}.baseline`), {readOnly: true});
  base.exec(`VACUUM INTO '${path.join(fixtures, `${name}.fresh`)}'`);
  base.close();
  fs.renameSync(path.join(fixtures, `${name}.fresh`), path.join(fixtures, name));
});
const sql = (name, text) => {
  const db = new DatabaseSync(path.join(fixtures, name));
  try { return /^\s*select/i.test(text) ? db.prepare(text).all().map((r) => Object.values(r)) : db.exec(text); } finally { db.close(); }
};

const browser = await chromium.launch();
const report = {date: new Date().toLocaleDateString('sv'), engine, flows: {}, photographs: []};
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 960}});
  page.setDefaultTimeout(6000);
  reset();
  await page.goto(process.env.SR_APP_URL);
  await prepare(page).catch(async (error) => { await page.screenshot({path: path.join(path.dirname(out), 'failed-prepare.png')}); throw error; });
  for (const [name, flow] of Object.entries(flows).filter(([key]) => !only.length || only.includes(key))) {
    reset();
    const began = Date.now();
    try {
      await flow.run(page, {sql, shot: async (file) => { await page.screenshot({path: path.join(screens, file)}); report.photographs.push(file); }, equal: (got, want, what) => {
        if (JSON.stringify(got) !== JSON.stringify(want)) throw Error(`${what}: expected ${JSON.stringify(want)}, found ${JSON.stringify(got)}`);
      }});
      report.flows[name] = {result: 'worked', controls: flow.controls};
    } catch (error) {
      report.flows[name] = {result: 'failed', controls: flow.controls, error: String(error.message).split('\n')[0].slice(0, 300)};
      await page.screenshot({path: path.join(path.dirname(out), `failed-${name}.png`)});
    }
    console.log(`${name}: ${report.flows[name].result} (${((Date.now() - began) / 1000).toFixed(1)} s) ${report.flows[name].error || ''}`);
  }
} finally { await browser.close(); reset(); }
fs.writeFileSync(out, `${JSON.stringify(report, null, 1)}\n`);
