/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////
// Photographs the navigator of every module in the running program, for the report's navigators page. Writes {date, photographs, missing: {module: why}}.
//
//   SR_APP_URL=... node tools/status_report/browser/navigators.mjs OUT.json SCREENS_DIR
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';

const [, , out, screens] = process.argv;
const HERE = path.dirname(new URL(import.meta.url).pathname);
const {chromium} = createRequire(path.join(process.env.SR_PLAYWRIGHT || path.resolve(HERE, '../../../web'), 'package.json'))('playwright');
const {navigators} = JSON.parse(fs.readFileSync(path.join(HERE, '../navigators.json'), 'utf8'));
const report = {date: new Date().toLocaleDateString('sv'), photographs: [], missing: {}};
const browser = await chromium.launch();
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 960}});
  page.setDefaultTimeout(6000);
  await page.goto(process.env.SR_APP_URL, {timeout: 40000});
  await page.waitForFunction(() => window.pgAdmin?.Browser?.CDEadminCommandContext, null, {timeout: 30000});
  await page.waitForTimeout(2000);
  const drawer = page.locator('[data-cdeadmin-qa-key="explorer-workspace"]:visible').first();
  for (const {module, opens, inside} of navigators) {
    try {
      await page.getByLabel(`Open ${opens}`, {exact: true}).first().click();
      await page.waitForTimeout(1800);
      const file = `navigator-${module.replaceAll('_', '-')}.png`;
      let shown = drawer;
      if (inside) {          // its navigator is a column of the page, not the drawer
        shown = (await page.getByText(inside, {exact: true}).last().evaluateHandle((e) => { while (e.parentElement && e.getBoundingClientRect().height < 300) e = e.parentElement; return e; })).asElement();
      } else {
        if (!await drawer.count()) await page.getByLabel('Toggle Left Side Drawer').first().click();
        await drawer.waitFor();
        await page.waitForTimeout(800);
      }
      await shown.screenshot({path: path.join(screens, file)});
      report.photographs.push(file);
    } catch (error) { report.missing[module] = String(error.message).split('\n')[0].slice(0, 200); }
  }
} finally { await browser.close(); }
fs.writeFileSync(out, `${JSON.stringify(report, null, 1)}\n`);
