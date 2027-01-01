/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Composed operation icons (owner direction 2026-12-26, hybrid method): the base is the icon of the object the operation
// works on, or, when the operation names a subject (a cache, a key, a log), the glyph of that subject; the badge, at its
// lower right, is the verb. A few operations (the PostgreSQL host tools) have a glyph drawn for that one operation. The key is ``operation.<verb class>.<resource kind>[.<subject>][.q_<qualifier>]``, made by
// ``cdeadmin/operation_icons.py`` from ``ui_descriptors/operation_icons.json``. The glyphs are drawn for ScratchBird Studio.

const GLYPHS = {
  create: <path d="M12 5v14M5 12h14" />,
  drop: <path d="M5 12h14" />,
  edit: <path d="M5 19l1-4L16 5l3 3L9 18z" />,
  set: <><path d="M4 8h16M4 16h16" /><circle cx="9" cy="8" r="2.4" /><circle cx="15" cy="16" r="2.4" /></>,
  enable: <><path d="M12 4v8" /><path d="M7 7.2a7 7 0 1 0 10 0" /></>,
  disable: <><circle cx="12" cy="12" r="8" /><path d="M6.5 6.5l11 11" /></>,
  inspect: <><circle cx="11" cy="11" r="6" /><path d="M16 16l4 4" /></>,
  check: <><path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z" /><path d="M9 12l2 2 4-4" /></>,
  analyze: <path d="M6 19v-6M12 19V6M18 19v-9" />,
  grant: <><circle cx="8" cy="12" r="3.5" /><path d="M11.5 12H20M17 12v3" /></>,
  revoke: <><circle cx="8" cy="12" r="3.5" /><path d="M11.5 12H20M17 12v3M4 4l16 16" /></>,
  backup: <path d="M12 15V4M8 8l4-4 4 4M5 20h14" />,
  restore: <path d="M12 4v11M8 11l4 4 4-4M5 20h14" />,
  import: <path d="M4 12h11M11 8l4 4-4 4M20 5v14" />,
  export: <path d="M4 5v14M8 12h12M16 8l4 4-4 4" />,
  start: <path d="M8 5l11 7-11 7z" />,
  stop: <path d="M6.5 6.5h11v11h-11z" />,
  pause: <path d="M8 5v14M16 5v14" />,
  cancel: <path d="M6 6l12 12M18 6L6 18" />,
  terminate: <><circle cx="12" cy="12" r="8.5" /><path d="M9 9h6v6H9z" /></>,
  refresh: <path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5" />,
  reset: <path d="M8 6L3 11l5 5M3 11h11a5 5 0 0 1 0 10H9" />,
  commit: <><circle cx="12" cy="12" r="8.5" /><path d="M8.5 12.5l2.5 2.5 4.5-5" /></>,
  clean: <path d="M7 19h12M5 15l9-9 5 5-6 6H8z" />,
  optimize: <path d="M13 3L5 13h6l-1 8 8-10h-6z" />,
  repair: <path d="M15 5.5a4 4 0 0 0-4.5 5.5L4.5 17a2 2 0 0 0 2.8 2.8l6-6A4 4 0 0 0 18.5 9l-2.5 2.5-2.5-.5-.5-2.5z" />,
  lock: <><path d="M6 11h12v9H6z" /><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3" /></>,
  attach: <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" />,
  detach: <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1M4 4l16 16" />,
  move: <path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" />,
  upgrade: <path d="M12 19V5M6 11l6-6 6 6" />,
  copy: <path d="M9 9h10v11H9zM5 15V4h10" />,
  host: <path d="M4 5h16v6H4zM4 13h16v6H4zM7.5 8h.01M7.5 16h.01" />,
  other: <path d="M6 12h.01M12 12h.01M18 12h.01" strokeWidth="3" />,
};

const SUBJECT_GLYPHS = {
  connection: <path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4" />,
  pragma: <path d="M9 4L7 20M17 4l-2 16M4 9h16M3.5 15h16" />,
  config: <><circle cx="12" cy="12" r="3.5" /><path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M5.6 18.4l1.8-1.8M16.6 7.4l1.8-1.8" /></>,
  limit: <path d="M4 17a8 8 0 1 1 16 0M12 17l4-5M6 17h.01M18 17h.01" />,
  size: <path d="M4 7v10M20 7v10M4 12h16M7 9l-3 3 3 3M17 9l3 3-3 3" />,
  memory: <path d="M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" />,
  storage: <path d="M4 14h16v5H4zM4 14l2.5-8h11L20 14M7.5 16.5h.01" />,
  schema: <path d="M9 4h6v4H9zM3 16h6v4H3zM15 16h6v4h-6zM12 8v4M6 16v-4h12v4" />,
  index: <path d="M4 6h12M4 12h8M4 18h6M16 15l4 3-4 3z" />,
  key: <><circle cx="8" cy="14" r="4" /><path d="M11 11l9-8M17 6l3 3" /></>,
  shield: <path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z" />,
  review: <><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="2.5" /></>,
  apply: <path d="M5 5h14v14H5zM8.5 12.5l2.5 2.5 4.5-5" />,
  diff: <path d="M4 4h7v16H4zM13 4h7v16h-7zM7.5 9v4M5.5 11h4M15.5 14h4" />,
  transform: <path d="M4 7h4l8 10h4M4 17h4l2-2.5M14 9.5L16 7h4M17 4l3 3-3 3M17 14l3 3-3 3" />,
  upload: <path d="M7 18a4 4 0 0 1-.7-7.9A5.5 5.5 0 0 1 17 9a4.5 4.5 0 0 1 .5 9M12 20v-8M9 14.5l3-3 3 3" />,
  capture: <><path d="M4 8h3l1.5-2h7L17 8h3v11H4z" /><circle cx="12" cy="14" r="3" /></>,
  status: <path d="M3 12h4l2.5-6 4 12 2.5-6H21" />,
  log: <path d="M6 3h9l4 4v14H6zM9 11h7M9 14.5h7M9 18h4" />,
  list: <path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01" />,
  extension: <path d="M9 4h3a2 2 0 1 1 4 0h3v5a2 2 0 1 0 0 4v5H4v-5a2 2 0 1 1 0-4V4z" />,
  attachment: <path d="M16 7.5l-7 7a2.1 2.1 0 0 0 3 3l7.5-7.5a4.2 4.2 0 0 0-6-6L6 11.5a6.3 6.3 0 0 0 9 9" />,
  replica: <path d="M4 5c0-1.1 2.7-2 6-2s6 .9 6 2-2.7 2-6 2-6-.9-6-2zM4 5v9c0 1.1 2.7 2 6 2M16 5v3M13 13h8v8h-8z" />,
  place: <><path d="M12 21s6.5-5.8 6.5-11a6.5 6.5 0 1 0-13 0c0 5.2 6.5 11 6.5 11z" /><circle cx="12" cy="10" r="2.5" /></>,
  clock: <path d="M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17M12 7.5V12l3 2" />,
  transaction: <path d="M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4" />,
  code: <path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 5l-4 14" />,
  engine: <><path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z" /><circle cx="12" cy="12" r="3" /></>,
  tool: <path d="M15 5.5a4 4 0 0 0-4.5 5.5L4.5 17a2 2 0 0 0 2.8 2.8l6-6A4 4 0 0 0 18.5 9l-2.5 2.5-2.5-.5-.5-2.5z" />,
  mode: <><path d="M8 7h8a5 5 0 0 1 0 10H8A5 5 0 0 1 8 7z" /><circle cx="16" cy="12" r="2" /></>,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4.5 20a7.5 7.5 0 0 1 15 0" /></>,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  array: <path d="M8 4H5v16h3M16 4h3v16h-3M9 12h.01M12 12h.01M15 12h.01" strokeWidth="2.6" />,
  delivery: <path d="M3.5 7.5L12 3l8.5 4.5v9L12 21l-8.5-4.5zM3.5 7.5L12 12l8.5-4.5M12 12v9" />,
  file: <path d="M6 3h8l4 4v14H6zM14 3v4h4" />,
  conflict: <path d="M12 4l9 16H3zM12 10v4M12 17.5h.01" />,
  tool_initdb: <path d="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v6c0 1.7 3.6 3 8 3M20 6v4M16.5 18.5h6M19.5 15.5v6" />,
  tool_controldata: <path d="M3.5 5h17v14h-17zM7 15a5 5 0 0 1 10 0M12 15l3-3.5M7 8.5h3" />,
  tool_walsummary: <path d="M4 5h4v4H4zM10 5h4v4h-4zM16 5h4v4h-4zM4 12h4v4H4zM10 12h4v4h-4zM4 19h16" />,
  tool_timing: <path d="M12 8v5l3 2M9 3h6M12 3v2.5M18.5 6l1.5-1.5M12 5.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15" />,
  tool_fsync: <path d="M4 4h13l3 3v13H4zM8 4v6h8V4M8 20v-6h8v6" />,
  tool_checksums: <path d="M18 5H7l6 7-6 7h11" />,
  tool_amcheck: <path d="M4 3h6v4H4zM2 13h5v4H2zM9 13h5v4H9zM7 7v3M4.5 10h6.5v3M16.5 10.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM19 17l2.5 2.5" />,
  tool_createsubscriber: <path d="M3 5c0-1 1.8-1.8 4-1.8s4 .8 4 1.8-1.8 1.8-4 1.8-4-.8-4-1.8zM3 5v10c0 1 1.8 1.8 4 1.8s4-.8 4-1.8V5M11 10h4M13 8l2 2-2 2M16 10a3 3 0 1 0 6 0 3 3 0 1 0-6 0" />,
  tool_resetwal: <path d="M4 5h10M4 10h7M4 15h5M14 14l-3 3 3 3M11 17h6a3 3 0 0 0 0-6h-2" />,
  tool_rewind: <path d="M11 6l-6 6 6 6M19 6l-6 6 6 6M4 21h16" />,
  tool_archivecleanup: <path d="M4 4h16v4H4zM5 8v11h14V8M9.5 12.5h5M9 16h6" />,
  tool_pgbench: <path d="M4 20h16M6 20v-7M11 20V7M16 20v-10M20 20V4" />,
  tool_upgrade: <path d="M12 3v11M8 7l4-4 4 4M4 18h16M4 21h10" />,
};

export const OPERATION_SUBJECT_CLASSES = Object.freeze(Object.keys(SUBJECT_GLYPHS));

const QUALIFIER_GLYPHS = {
  apply: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  review: <><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="2.5" /></>,
  status: <path d="M3 12h4l2.5-6 4 12 2.5-6H21" />,
  upload: <path d="M12 19V5M6 11l6-6 6 6" />,
  export: <path d="M5 12h14M13 6l6 6-6 6" />,
  backup: <path d="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3v12c0 1.7-3.6 3-8 3s-8-1.3-8-3zM4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />,
  check: <path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM9 12l2 2 4-4" />,
  list: <path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01" />,
  receipt: <path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6" />,
  engine: <><path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z" /><circle cx="12" cy="12" r="3" /></>,
  files: <path d="M6 3h8l4 4v14H6zM14 3v4h4" />,
  reconcile: <path d="M5 5l7 7 7-7M12 12v8" />,
  delivery: <path d="M3.5 7.5L12 3l8.5 4.5v9L12 21l-8.5-4.5zM3.5 7.5L12 12l8.5-4.5M12 12v9" />,
  vdbe: <path d="M8 7l-5 5 5 5M16 7l5 5-5 5" />,
  enable: <><path d="M12 4v8" /><path d="M7 7.2a7 7 0 1 0 10 0" /></>,
  configure: <><path d="M4 8h16M4 16h16" /><circle cx="9" cy="8" r="2.4" /><circle cx="15" cy="16" r="2.4" /></>,
  placement: <><path d="M12 21s6.5-5.8 6.5-11a6.5 6.5 0 1 0-13 0c0 5.2 6.5 11 6.5 11z" /><circle cx="12" cy="10" r="2.5" /></>,
  cache: <path d="M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4" />,
  catalog: <path d="M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM8 4v13" />,
  copy: <path d="M9 9h10v11H9zM5 15V4h10" />,
  size: <path d="M4 12h16M7 9l-3 3 3 3M17 9l3 3-3 3" />,
  mode: <><path d="M8 7h8a5 5 0 0 1 0 10H8A5 5 0 0 1 8 7z" /><circle cx="16" cy="12" r="2" /></>,
  flush: <path d="M7 19h12M5 15l9-9 5 5-6 6H8z" />,
  reindex: <path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5" />,
  create: <path d="M12 5v14M5 12h14" />,
  partition: <path d="M12 3v6M12 9l-6 6v6M12 9l6 6v6" />,
  reset: <path d="M8 6L3 11l5 5M3 11h11a5 5 0 0 1 0 10H9" />,
  rename: <path d="M5 19l1-4L16 5l3 3L9 18z" />,
  remove: <><circle cx="12" cy="12" r="8.5" /><path d="M8 12h8" /></>,
  diff: <path d="M4 4h7v16H4zM13 4h7v16h-7zM7.5 9v4M5.5 11h4M15.5 14h4" />,
  trigger: <path d="M13 3L5 13h6l-1 8 8-10h-6z" />,
  close: <><circle cx="12" cy="12" r="8.5" /><path d="M9 9l6 6M15 9l-6 6" /></>,
  body: <path d="M9 4c-2 0-3 1-3 3v2c0 1.5-1 3-2 3 1 0 2 1.5 2 3v2c0 2 1 3 3 3M15 4c2 0 3 1 3 3v2c0 1.5 1 3 2 3-1 0-2 1.5-2 3v2c0 2-1 3-3 3" />,
  full: <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />,
  result: <path d="M4 5h16v14H4zM4 10h16M10 10v9" />,
  checkpoint: <path d="M6 21V4M6 5h11l-2 4 2 4H6" />,
  replica: <path d="M4 5c0-1.1 2.7-2 6-2s6 .9 6 2-2.7 2-6 2-6-.9-6-2zM4 5v9c0 1.1 2.7 2 6 2M16 5v3M13 13h8v8h-8z" />,
  logs: <path d="M6 3h9l4 4v14H6zM9 11h7M9 14.5h7M9 18h4" />,
  run: <path d="M8 5l11 7-11 7z" />,
  temp: <path d="M7 3h10M7 21h10M8 3v4l4 5-4 5v4M16 3v4l-4 5 4 5v4" />,
  trusted: <><path d="M6 11h12v9H6z" /><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3" /></>,
  capture: <><path d="M4 8h3l1.5-2h7L17 8h3v11H4z" /><circle cx="12" cy="14" r="3" /></>,
  keys: <><circle cx="8" cy="14" r="4" /><path d="M11 11l9-8M17 6l3 3" /></>,
};

export const OPERATION_QUALIFIER_CLASSES = Object.freeze(Object.keys(QUALIFIER_GLYPHS));

export const OPERATION_VERB_CLASSES = Object.freeze(Object.keys(GLYPHS));

const KEY = /^operation\.([a-z0-9_]+)\.([a-z0-9_]+)(?:\.([a-z0-9_]+))?(?:\.([a-z0-9_]+))?$/;
const cache = new Map();

function renderBase(def, props) {
  if(def.kind === 'component') {
    const Base = def.component;
    return <Base {...props} />;
  }
  if(def.kind === 'svg') return <img {...props} src={def.svgUrl} alt="" />;
  return <i {...props} className={def.className} />;
}

export function SubjectGlyph({subject, ...props}) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      {SUBJECT_GLYPHS[subject]}
    </svg>
  );
}

export function QualifierBadge({qualifier, ...props}) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      {QUALIFIER_GLYPHS[qualifier]}
    </svg>
  );
}

export function VerbBadge({verb, ...props}) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      {GLYPHS[verb] || GLYPHS.other}
    </svg>
  );
}

// resolve(key) gives the definition of the base (object) icon; the registry passes its own resolver.
export function composeOperationDefinition(key, resolve, category) {
  const match = KEY.exec(key);
  if(!match) return null;
  if(cache.has(key)) return cache.get(key);
  const verb = GLYPHS[match[1]] ? match[1] : 'other';
  const kind = match[2];
  const rest = [match[3], match[4]].filter(Boolean);
  const qualifierName = (rest.find((seg) => seg.startsWith('q_')) || '').slice(2);
  const qualifier = QUALIFIER_GLYPHS[qualifierName] ? qualifierName : '';
  const subjectName = rest.find((seg) => !seg.startsWith('q_')) || '';
  const subject = SUBJECT_GLYPHS[subjectName] ? subjectName : '';
  const base = subject ? null : resolve(`object.${kind}`);
  function ComposedOperationIcon({style, ...props}) {
    return (
      <span {...props} style={{position: 'relative', display: 'inline-flex', width: '1em', height: '1em', flexShrink: 0, ...style}}>
        {subject ?
          <SubjectGlyph subject={subject} data-subject={subject} style={{width: '100%', height: '100%'}} /> :
          renderBase(base, {style: {width: '100%', height: '100%'}, 'aria-hidden': true, focusable: 'false'})}
        <VerbBadge verb={verb} data-verb={verb} style={{
          position: 'absolute', right: '-12%', bottom: '-12%', width: '58%', height: '58%', borderRadius: '50%',
          background: 'var(--tib-surface, #fff)', padding: '6%', boxSizing: 'border-box',
        }} />
        {qualifier && <QualifierBadge qualifier={qualifier} data-qualifier={qualifier} style={{
          position: 'absolute', right: '-12%', top: '-12%', width: '50%', height: '50%', borderRadius: '50%',
          background: 'var(--tib-surface, #fff)', padding: '5%', boxSizing: 'border-box',
        }} />}
      </span>
    );
  }
  const definition = Object.freeze({
    key, category, kind: 'component', component: ComposedOperationIcon, darkComponent: null,
    label: `${verb} ${subject || kind}${qualifier ? ` ${qualifier}` : ''}`.replace(/_/g, ' '), license: 'PostgreSQL', attribution: 'ScratchBird Software Inc.',
    composed: Object.freeze({verb, kind, subject, qualifier, baseKey: base ? base.key : ''}),
  });
  cache.set(key, definition);
  return definition;
}
