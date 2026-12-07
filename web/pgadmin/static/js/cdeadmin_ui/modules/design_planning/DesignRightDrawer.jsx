/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The right drawer of Design & Planning (docs/UI_PATTERNS.md section 7): with a design open it shows that design's properties, its save points (the history, newest first) and its notes; on Home
// it shows what is new and tips. Notes attached to diagram elements are stored in DDNN, which is planned, and the drawer says so instead of showing an empty box.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {StatusMark} from '../../status/StatusMark';
import {DesignStoreClient} from '../../integrations/ddn/sharedDesignLibrary';
import {useDesignSelection} from './designSelection';
import {STATUS_WORD} from './DesignPlanningHome';

const Section = ({title, children}) => (
  <section aria-label={title} style={{marginBottom: 14}}>
    <h3 style={{margin: '0 0 6px', fontSize: '0.6875rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--sr-text-secondary)'}}>{title}</h3>
    {children}
  </section>
);
Section.propTypes = {title: PropTypes.string.isRequired, children: PropTypes.node};

const Row = ({label, value}) => (
  <div style={{display: 'flex', justifyContent: 'space-between', gap: 8, padding: '3px 0', fontSize: '0.8125rem'}}>
    <span style={{color: 'var(--sr-text-secondary)'}}>{label}</span><span>{value}</span>
  </div>
);
Row.propTypes = {label: PropTypes.string.isRequired, value: PropTypes.node};

export default function DesignRightDrawer({client}) {
  const selection = useDesignSelection();
  const item = selection.tab === 'item' ? selection.open : null;
  const [versions, setVersions] = useState(null);
  const [error, setError] = useState('');
  const store = client || new DesignStoreClient();
  useEffect(() => {
    if (!item) { setVersions(null); setError(''); return undefined; }
    let live = true;
    setVersions(null); setError('');
    Promise.resolve(store.listVersions(item.projectId, item.designId))
      .then((answer) => { if (live) setVersions(Array.isArray(answer) ? answer : (answer?.versions || [])); })
      .catch((e) => { if (live) { setError(e?.message || gettext('The history could not be read.')); setVersions([]); } });
    return () => { live = false; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item?.projectId, item?.designId, selection.changes]);

  if (!item) {
    return (
      <Box sx={{padding: '12px 14px', overflow: 'auto', height: '100%'}} data-testid="design-right-drawer" role="complementary" aria-label={gettext('What is new')}>
        <Section title={gettext('What is new')}>
          <ul style={{margin: 0, paddingLeft: 18, fontSize: '0.8125rem'}}>
            <li>{gettext('Models and cubes open here as tabs; the Design Navigator lists everything the module designs.')}</li>
            <li>{gettext('Cubes now have calculated measures, KPIs, hierarchies and many-to-many bridges, and cannot be accepted until their database changes were reviewed.')}</li>
          </ul>
        </Section>
        <Section title={gettext('Tips')}>
          <p style={{margin: 0, fontSize: '0.8125rem'}}>{gettext('Choose a planned surface in the navigator to see what it will do and what it waits on.')}</p>
        </Section>
      </Box>);
  }
  const newest = (versions || [])[0];
  return (
    <Box sx={{padding: '12px 14px', overflow: 'auto', height: '100%'}} data-testid="design-right-drawer" role="complementary" aria-label={gettext('Properties and history')}>
      <Section title={gettext('Properties')}>
        <Row label={gettext('Name')} value={item.name || item.designId} />
        <Row label={gettext('Kind')} value={item.kind === 'cube' ? gettext('Cube') : gettext('Data model')} />
        <Row label={gettext('Project')} value={item.projectId} />
        {newest ? <Row label={gettext('Latest save point')} value={`v${newest.version} · ${STATUS_WORD[newest.status] || newest.status}`} /> : null}
        {newest?.saved_at ? <Row label={gettext('Saved')} value={String(newest.saved_at).replace('T', ' ').slice(0, 16)} /> : null}
      </Section>
      <Section title={gettext('History')}>
        {error ? <div role="alert">{error}</div> : versions === null ? <div role="status">{gettext('Loading…')}</div>
          : versions.length === 0 ? <div role="note">{gettext('No save points yet. Save a version to start the history.')}</div> : (
            <ol aria-label={gettext('Save points')} style={{margin: 0, paddingLeft: 18, fontSize: '0.8125rem'}}>
              {versions.slice(0, 12).map((v) => (
                <li key={v.version}>v{v.version} · {STATUS_WORD[v.status] || v.status}{v.note ? ` · ${v.note}` : ''}{v.accepted_by ? ` · ${gettext('accepted')}` : ''}
                  {v.saved_at ? <small style={{color: 'var(--sr-text-muted)'}}>{` ${String(v.saved_at).slice(0, 10)}`}</small> : null}</li>))}
            </ol>)}
      </Section>
      <Section title={gettext('Notes')}>
        <div style={{fontSize: '0.8125rem'}}><StatusMark state="planned" /> {gettext('Notes on diagram elements are stored in DDNN, which the DDN tools do not support yet.')}</div>
      </Section>
    </Box>
  );
}

DesignRightDrawer.propTypes = {client: PropTypes.object};
