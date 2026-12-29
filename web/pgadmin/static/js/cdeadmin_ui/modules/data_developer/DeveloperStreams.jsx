/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Streams drawer of the Data Developer (docs/UI_PATTERNS.md UI-D3, mockup data_developer/00-home.html): a board of the person's own data-moving work grouped Needs action, Running and Idle
// with counts, above the list of the module's surfaces (a surface that is not built is marked PLANNED and opens its status page). A run is recorded when it ends, so Running says that nothing
// is recorded as running yet instead of showing an empty box; an unknown outcome needs action and is never shown as done (DD-D17).

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {StatusMark} from '../../status/StatusMark';
import {MaskedCopyClient, maskedCopyError} from './maskedCopyClient';
import {developerSelection, useDeveloperSelection} from './developerSelection';
import {STATUS_PAGES} from './statusPages';

const SURFACE_OF = {masked_copy: ['copy'], test_data: ['testdata'], import: ['status', 'move'], export: ['status', 'move'], transfer: ['status', 'move'], pipeline: ['status', 'pipelines'],
  capture: ['status', 'capture'], deploy: ['status', 'deploy'], replication: ['status', 'replication']};
const kindOf = (item) => String(item.kind || '').replace(/^job\./, '');
const MARK = {failed: 'failed', unknown: 'unknown', ok: 'ok', info: 'ok'};
const OUTCOME_WORD = {failed: gettext('failed'), unknown: gettext('outcome unknown'), ok: gettext('finished'), cancelled: gettext('cancelled'), info: gettext('finished')};

function Heading({children, count}) {
  return (
    <div style={{display: 'flex', justifyContent: 'space-between', padding: '10px 10px 4px', fontSize: '0.6875rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--sr-text-secondary)'}}>
      <span>{children}</span><span>{count}</span>
    </div>
  );
}
Heading.propTypes = {children: PropTypes.node, count: PropTypes.number};

function Row({label, selected, onClick, planned, partly}) {
  return (
    <Box component="button" type="button" role="treeitem" aria-selected={selected} onClick={onClick}
      sx={{display: 'flex', width: '100%', justifyContent: 'space-between', alignItems: 'center', gap: '8px', padding: '6px 10px', border: 0, textAlign: 'left',
        background: selected ? 'var(--sr-surface-selected)' : 'transparent', color: 'text.primary', font: 'inherit', fontSize: '0.8125rem', cursor: 'pointer'}}>
      <span>{label}</span>{partly ? <Box component="span" sx={{fontSize: '0.6875rem', color: 'var(--sr-text-muted)'}}>{gettext('Partly built')}</Box> : planned ? <StatusMark state="planned" /> : null}
    </Box>
  );
}
Row.propTypes = {label: PropTypes.string.isRequired, selected: PropTypes.bool, onClick: PropTypes.func.isRequired, planned: PropTypes.bool, partly: PropTypes.bool};

export default function DeveloperStreams({client}) {
  const selection = useDeveloperSelection();
  const api = useMemo(() => client || new MaskedCopyClient(), [client]);
  const [streams, setStreams] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    try { setStreams(await api.streams()); setError(''); } catch (e) { setError(maskedCopyError(e)); setStreams({needs_action: [], running: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}}); }
  }, [api]);
  useEffect(() => { load(); }, [load, selection.changes]);
  const open = (item) => {
    const [tab, id] = SURFACE_OF[kindOf(item)] || ['home'];
    if (tab === 'status') developerSelection.showStatus(id); else developerSelection.show(tab);
  };
  const group = (title, items, count, empty) => (
    <section aria-label={title}>
      <Heading count={count}>{title}</Heading>
      {error ? null : items.length === 0 ? <div role="note" style={{padding: '2px 10px 8px', fontSize: '0.8125rem', color: 'var(--sr-text-secondary)'}}>{empty}</div> : (
        <ul style={{listStyle: 'none', margin: 0, padding: 0}}>
          {items.map((item) => (
            <li key={item.id}>
              <Box component="button" type="button" onClick={() => open(item)} aria-label={`${item.label}: ${OUTCOME_WORD[item.outcome] || item.outcome}`}
                sx={{display: 'block', width: '100%', padding: '5px 10px', border: 0, textAlign: 'left', background: 'transparent', color: 'text.primary', font: 'inherit', fontSize: '0.8125rem', cursor: 'pointer'}}>
                {MARK[item.outcome] || item.outcome !== 'cancelled' ? <StatusMark state={MARK[item.outcome] || 'unknown'} /> : <span>○ {gettext('cancelled')}</span>} {item.label}
                <div style={{fontSize: '0.75rem', color: 'var(--sr-text-muted)'}}>{item.summary}{item.at ? ` · ${String(item.at).replace('T', ' ').slice(0, 16)}` : ''}</div>
              </Box>
            </li>))}
        </ul>)}
    </section>
  );
  return (
    <Box data-testid="developer-streams" sx={{height: '100%', overflow: 'auto'}}>
      {error ? <div role="alert" style={{padding: 10}}>{error}</div> : null}
      {streams === null ? <div role="status" style={{padding: 10}}>{gettext('Loading…')}</div> : (
        <>
          {group(gettext('Needs action'), streams.needs_action, streams.counts.needs_action, gettext('Nothing failed and no outcome is unknown.'))}
          {group(gettext('Running'), streams.running, streams.counts.running, streams.running_note || gettext('Nothing is running.'))}
          {group(gettext('Idle'), streams.idle, streams.counts.idle, gettext('Nothing has finished yet. Finished copies and runs appear here.'))}
        </>)}
      <Heading count={STATUS_PAGES.length + 3}>{gettext('Surfaces')}</Heading>
      <Box role="tree" aria-label={gettext('Surfaces')}>
        <Row label={gettext('Home')} selected={selection.tab === 'home'} onClick={() => developerSelection.home()} />
        <Row label={gettext('Test data')} selected={selection.tab === 'testdata'} onClick={() => developerSelection.show('testdata')} />
        <Row label={gettext('Masked copy')} selected={selection.tab === 'copy'} onClick={() => developerSelection.show('copy')} />
        {STATUS_PAGES.map((p) => <Row key={p.id} label={p.label} planned={!p.rows.some((r) => r[2] !== 'not_built')} partly={p.rows.some((r) => r[2] !== 'not_built')} selected={selection.tab === 'status' && selection.status === p.id} onClick={() => developerSelection.showStatus(p.id)} />)}
      </Box>
    </Box>
  );
}

DeveloperStreams.propTypes = {client: PropTypes.object};
