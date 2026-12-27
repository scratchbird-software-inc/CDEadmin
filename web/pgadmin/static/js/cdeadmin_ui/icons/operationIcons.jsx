/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Composed operation icons (owner direction 2026-12-26, hybrid method): the base is the icon of the object the operation
// works on and the badge, at its lower right, is the verb. The key is ``operation.<verb class>.<resource kind>``, made by
// ``cdeadmin/operation_icons.py`` from ``ui_descriptors/operation_icons.json``. The badges are drawn for ScratchRobin.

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

export const OPERATION_VERB_CLASSES = Object.freeze(Object.keys(GLYPHS));

const KEY = /^operation\.([a-z0-9_]+)\.([a-z0-9_]+)$/;
const cache = new Map();

function renderBase(def, props) {
  if(def.kind === 'component') {
    const Base = def.component;
    return <Base {...props} />;
  }
  if(def.kind === 'svg') return <img {...props} src={def.svgUrl} alt="" />;
  return <i {...props} className={def.className} />;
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
  const base = resolve(`object.${kind}`);
  function ComposedOperationIcon({style, ...props}) {
    return (
      <span {...props} style={{position: 'relative', display: 'inline-flex', width: '1em', height: '1em', flexShrink: 0, ...style}}>
        {renderBase(base, {style: {width: '100%', height: '100%'}, 'aria-hidden': true, focusable: 'false'})}
        <VerbBadge verb={verb} data-verb={verb} style={{
          position: 'absolute', right: '-12%', bottom: '-12%', width: '58%', height: '58%', borderRadius: '50%',
          background: 'var(--tib-surface, #fff)', padding: '6%', boxSizing: 'border-box',
        }} />
      </span>
    );
  }
  const definition = Object.freeze({
    key, category, kind: 'component', component: ComposedOperationIcon, darkComponent: null,
    label: `${verb} ${kind}`.replace(/_/g, ' '), license: 'PostgreSQL', attribution: 'ScratchBird Software Inc.',
    composed: Object.freeze({verb, kind, baseKey: base.key}),
  });
  cache.set(key, definition);
  return definition;
}
