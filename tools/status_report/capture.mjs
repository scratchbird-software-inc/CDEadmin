/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Verifies the report's diagrams with the vendored notation verifier and captures each one as SVG from the vendored reference viewer in a real browser, so the measured
// text is the viewer's own. Reads {name: {text, views: [id]}} as JSON on standard input, writes <out>/<view id>.svg and prints {name: {diagnostics}}.
//
//   node tools/status_report/capture.mjs OUT_DIR            (SR_PLAYWRIGHT: folder that holds the playwright package)
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath, pathToFileURL} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DDN = path.resolve(HERE, '../../web/pgadmin/static/vendor/ddn/current');
const INTER = path.resolve(HERE, '../../web/pgadmin/static/fonts/notation/inter/Inter-Variable.woff2');
const out = process.argv[2];
const documents = JSON.parse(fs.readFileSync(0, 'utf8'));
const report = {};

const kit = await import(pathToFileURL(path.join(DDN, 'complete/ddn-verifier.js')).href);
const verifier = kit.createVerifier(kit.createCompleteRuntimeOptions());
for (const [name, {text}] of Object.entries(documents)) {
  const answer = await kit.verifySourcesWithModel(verifier, kit.createSourceSet({'design.ddn': text}, 'design.ddn'), {scope: {kind: 'workarea'}, purpose: 'view', level: 'semantic'});
  report[name] = {diagnostics: ((answer.report ? answer.report.diagnostics : answer.diagnostics) || []).map((d) => `${d.severity} ${d.code}: ${d.message}`)};
}
verifier.destroy();
if (out && Object.values(report).every((r) => r.diagnostics.length === 0)) {
  const {chromium} = createRequire(path.join(process.env.SR_PLAYWRIGHT || path.resolve(HERE, '../../web'), 'package.json'))('playwright');
  const types = {'.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2', '.css': 'text/css'};
  const server = http.createServer((request, response) => {
    const file = path.join(DDN, decodeURIComponent(new URL(request.url, 'http://x').pathname));
    if (request.url === '/page') { response.setHeader('content-type', 'text/html'); response.end('<!doctype html><meta charset="utf-8"><style>@font-face{font-family:Inter;src:url(/inter.woff2)}body{font-family:Inter}</style><div id="host" style="width:1400px;height:900px"></div>'); return; }
    if (request.url === '/inter.woff2') { response.setHeader('content-type', 'font/woff2'); fs.createReadStream(INTER).pipe(response); return; }
    if (!file.startsWith(DDN + path.sep) || !fs.existsSync(file)) { response.statusCode = 404; response.end(); return; }
    response.setHeader('content-type', types[path.extname(file)] || 'application/octet-stream');
    fs.createReadStream(file).pipe(response);
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 940}});
    await page.goto(`http://127.0.0.1:${server.address().port}/page`);
    fs.mkdirSync(out, {recursive: true});
    for (const {text, views} of Object.values(documents)) {
      const svgs = await page.evaluate(async ([ids, source]) => {
        await document.fonts.load('16px Inter');
        const api = await import('/complete/ddn-viewer.js');
        const runtime = api.createRuntime(api.createCompleteRuntimeOptions());
        const viewer = api.createViewer(document.getElementById('host'), {runtime, controls: 'host'});
        try {
          const opened = await viewer.open({entry: 'design.ddn', files: [{id: 'design.ddn', text: source, revision: '1', encoding: 'utf-8', writable: false}]});
          const bad = (opened.diagnostics || []).filter((d) => d.severity === 'error');
          if (bad.length) throw Error(JSON.stringify(bad));
          const drawn = {};
          for (const id of ids) {
            const taken = await viewer.capture({scope: {kind: 'view', target: {file: 'design.ddn', id}}, format: 'svg', extent: 'content', includePreview: false, partial: 'reject', stale: 'reject'});
            if (!taken.ok) throw Error(`${id}: ${JSON.stringify(taken).slice(0, 600)}`);
            drawn[id] = await taken.artifacts[0].blob.text();
          }
          return drawn;
        } finally { viewer.destroy(); runtime.destroy(); }
      }, [views, text]);
      for (const [id, svg] of Object.entries(svgs)) fs.writeFileSync(path.join(out, `${id}.svg`), svg);
    }
  } finally { await browser.close(); server.close(); }
}
process.stdout.write(JSON.stringify(report));
