/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The program's own icon registry, run outside a browser: icon key in, drawing out. A key the registry does not know gets the general fallback drawing in the program; here it gets
// `real: false`, so a report can say that the icon is still to be made.
const fs = require('node:fs');
const Module = require('node:module');
const path = require('node:path');

const WEB = path.resolve(__dirname, '../../web');
const UI = path.join(WEB, 'pgadmin/static/js/cdeadmin_ui');
const need = Module.createRequire(path.join(WEB, 'package.json'));
const babel = need('@babel/core');
const React = need('react');
const {renderToStaticMarkup} = need('react-dom/server');

function load() {
  const known = new Map();
  const open = (file) => {
    if (known.has(file)) return known.get(file).exports;
    const made = {exports: {}};
    known.set(file, made);
    const {code} = babel.transformSync(fs.readFileSync(file, 'utf8'), {filename: file, babelrc: false, configFile: false, plugins: [need.resolve('@babel/plugin-transform-modules-commonjs')], presets: [[need.resolve('@babel/preset-react'), {runtime: 'classic'}]]});
    const ask = (name) => {
      if (!name.startsWith('.') && !name.startsWith('sources/')) return need(name);
      const [bare] = name.split('?');
      const at = path.resolve(path.dirname(file), bare);
      if (bare.endsWith('.svg')) {
        const text = fs.readFileSync(at, 'utf8').replace(/<\?xml[^>]*\?>|<!--[\s\S]*?-->|<!DOCTYPE[^>]*>/g, '').trim();
        return {__esModule: true, default: () => React.createElement('svg', {'data-raw': text})};
      }
      const found = [at, `${at}.js`, `${at}.jsx`, path.join(at, 'index.js')].find((x) => fs.existsSync(x) && fs.statSync(x).isFile());
      if (!found) throw Error(`The icon registry asks for ${name}, which is not there`);
      return open(found);
    };
    new Function('require', 'module', 'exports', 'React', code)(ask, made, made.exports, React);
    return made.exports;
  };
  return open(path.join(UI, 'icons/registry.js'));
}

/** `{key: {svg, real, label}}` for the icon keys asked for. */
module.exports.draw = function draw(keys) {
  const {resolveIconDefinition} = load();
  const out = {};
  for (const key of new Set(keys)) {
    if (!key) continue;
    const found = resolveIconDefinition(key);
    let svg = '';
    if (found.component) {
      svg = renderToStaticMarkup(React.createElement(found.component, {}));
      const raw = svg.match(/^<svg data-raw="([\s\S]*)"><\/svg>$/);
      if (raw) svg = raw[1].replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&#x27;/g, '\'').replace(/&amp;/g, '&');
    }
    out[key] = {svg, real: Boolean(svg) && (found.key === key || key.startsWith('operation.')), label: found.label};
  }
  return out;
};
