/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// A named import that the target never exports is `undefined` at runtime, and React fails only when that
// component renders (G1: the Query Tool result toolbar imported QueryFetchLimitsPopover, which did not exist).
// Check every named import from the shared cdeadmin_ui library, across the application sources.
import fs from 'fs';
import path from 'path';

const webRoot = path.resolve(__dirname, '../../../pgadmin');
const IMPORT = /import\s*\{([^}]+)\}\s*from\s*['"]sources\/cdeadmin_ui(\/[^'"]*)?['"]/g;

function sourceFiles(dir, found = []) {
  fs.readdirSync(dir, {withFileTypes: true}).forEach((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (!['node_modules', 'generated', 'vendor', 'regression'].includes(entry.name)) sourceFiles(full, found);
    } else if (/\.(jsx?|tsx?)$/.test(entry.name)) {
      found.push(full);
    }
  });
  return found;
}

function collect() {
  const wanted = new Map();
  sourceFiles(webRoot).forEach((file) => {
    const text = fs.readFileSync(file, 'utf8');
    let m;
    IMPORT.lastIndex = 0;
    while ((m = IMPORT.exec(text)) !== null) {
      const target = `sources/cdeadmin_ui${m[2] || ''}`;
      m[1].split(',').map((n) => n.trim().split(/\s+as\s+/)[0]).filter(Boolean).forEach((name) => {
        if (!wanted.has(target)) wanted.set(target, new Map());
        wanted.get(target).set(name, path.relative(webRoot, file));
      });
    }
  });
  return wanted;
}

// The modules are loaded while the suite is defined: the stores they pull in register jest hooks on load.
describe('named imports from sources/cdeadmin_ui', () => {
  const wanted = collect();
  wanted.forEach((names, target) => {
     
    const loaded = require(target);
    it(`${target} exports what the sources import`, () => {
      const missing = [];
      names.forEach((file, name) => {
        if (loaded[name] === undefined) missing.push(`${name} (used in ${file})`);
      });
      expect(missing).toEqual([]);
    });
  });
});
