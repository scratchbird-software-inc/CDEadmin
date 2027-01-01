/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Checks the report's diagrams with the vendored notation verifier: what Studio writes must also be right for the notation's own tools.
// Reads {name: {text}} as JSON on standard input and prints {name: {diagnostics}}. tools/tests/test_status_report.py runs it.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DDN = path.resolve(HERE, '../../web/pgadmin/static/vendor/ddn/current');
const documents = JSON.parse(fs.readFileSync(0, 'utf8'));
const report = {};

const kit = await import(pathToFileURL(path.join(DDN, 'complete/sbn-verifier.js')).href);
const verifier = kit.createVerifier(kit.createCompleteRuntimeOptions());
for (const [name, {text}] of Object.entries(documents)) {
  const answer = await kit.verifySourcesWithModel(verifier, kit.createSourceSet({'design.sbnd': text}, 'design.sbnd'), {scope: {kind: 'workarea'}, purpose: 'view', level: 'semantic'});
  report[name] = {diagnostics: ((answer.report ? answer.report.diagnostics : answer.diagnostics) || []).map((d) => `${d.severity} ${d.code}: ${d.message}`)};
}
verifier.destroy();
process.stdout.write(JSON.stringify(report));
