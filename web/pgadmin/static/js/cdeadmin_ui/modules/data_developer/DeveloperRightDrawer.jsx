/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The right drawer of the Data Developer: the limits of the engine whose connection is selected (docs/DATA_DEVELOPER.md DD-LIM, DD-D9, DD-D11), every feature supported, limited, not viable or
// still to establish, each with its reason and never hidden. The person can look at another engine's limits; the engine of the first open connection is the default.

import {useMemo} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Select} from '../../primitives/Choice';
import {StatusMark} from '../../status/StatusMark';
import {useSQLConnections} from '../../editors/SQLConnections';
import {ENGINES, ENGINE_WORDS, STATE_MARK, STATE_WORDS, engineOf, limitsFor, summaryFor} from './limits';
import {developerSelection, useDeveloperSelection} from './developerSelection';

export default function DeveloperRightDrawer() {
  const selection = useDeveloperSelection();
  const {entries, selected} = useSQLConnections();
  const current = entries.find((e) => e.id === selected) || entries[0] || null;
  const engine = selection.engine || (current ? engineOf(current) : 'postgresql');
  const rows = useMemo(() => limitsFor(engine), [engine]);
  const counts = summaryFor(engine);
  const word = ENGINE_WORDS[engine] || engine;
  return (
    <Box data-testid="developer-right-drawer" role="complementary" aria-label={`${gettext('Limits')}: ${word}`} sx={{padding: '12px 14px', overflow: 'auto', height: '100%'}}>
      <h3 style={{margin: '0 0 6px', fontSize: '0.6875rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--sr-text-secondary)'}}>{gettext('Limits for this engine')}</h3>
      <Select label={gettext('Engine')} value={ENGINES.includes(engine) ? engine : ''} options={ENGINES.map((e) => ({value: e, label: ENGINE_WORDS[e]}))} onChange={(v) => developerSelection.chooseEngine(v)} />
      <p style={{margin: '8px 0', fontSize: '0.8125rem'}}>
        {current && !selection.engine ? `${gettext('From the selected connection')} (${current.label || current.id}). ` : ''}
        {counts.supported} {gettext('supported')} · {counts.limited} {gettext('limited')} · {counts.not_viable} {gettext('not viable')} · {counts.unknown} {gettext('to establish')}
      </p>
      <ul aria-label={gettext('Limits')} style={{listStyle: 'none', margin: 0, padding: 0}}>
        {rows.map((r) => (
          <li key={r.id} style={{padding: '6px 0', borderBottom: '1px solid var(--sr-border-subtle)', fontSize: '0.8125rem'}}>
            <div style={{display: 'flex', justifyContent: 'space-between', gap: 8}}><strong>{r.label}</strong><StatusMark state={STATE_MARK[r.state]} detail={STATE_WORDS[r.state]} /></div>
            <div style={{color: 'var(--sr-text-secondary)', fontSize: '0.75rem'}}>{r.reason}</div>
          </li>))}
      </ul>
    </Box>
  );
}

DeveloperRightDrawer.propTypes = {};
