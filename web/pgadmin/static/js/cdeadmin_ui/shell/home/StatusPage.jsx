/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The status page of a surface that is not (fully) built, shared by the modules (docs/DESIGN_PLANNING.md DP-D9, docs/DATA_DEVELOPER.md DD-D9): what it will do, row by row with its requirement ids and honest state, what exists today that is related and
// what it waits on. Nothing here is a control that does not work.

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {StatusMark} from '../../status/StatusMark';

export const STATE = Object.freeze({built: 'Built', partly: 'Partly', not_built: 'Not built'});
const MARK = {built: 'ok', partly: 'warning', not_built: 'planned'};

export default function StatusPage({surface, testId, onHome, actions = null}) {
  if (!surface) return <Box sx={{padding: '16px 20px'}} role="alert">{gettext('That part of the module is not known.')}</Box>;
  return (
    <Box sx={{padding: '16px 20px', overflow: 'auto', height: '100%'}} data-testid={testId} role="region" aria-label={surface.label}>
      <h2 style={{margin: '0 0 4px', fontSize: '0.9375rem', fontWeight: 700}}>{surface.label} <StatusMark state="planned" /></h2>
      <p style={{margin: '0 0 12px', color: 'var(--sr-text-secondary)'}}>{surface.summary}</p>
      <p style={{margin: '0 0 12px'}}>{gettext('This is planned and not offered as working. What the specification asks for, and what exists today:')}</p>
      <table aria-label={gettext('Requirements')} style={{borderCollapse: 'collapse', width: '100%', fontSize: '0.8125rem'}}>
        <thead><tr>{[gettext('Requirement'), gettext('What it does'), gettext('State'), gettext('Today')].map((h) => <th key={h} scope="col" style={{textAlign: 'left', padding: '6px 8px', borderBottom: '1px solid var(--sr-border-default)'}}>{h}</th>)}</tr></thead>
        <tbody>
          {surface.rows.map(([rid, what, state, note], i) => (
            <tr key={`${rid}-${i}`}>
              <td style={{padding: '6px 8px', borderBottom: '1px solid var(--sr-border-subtle)', whiteSpace: 'nowrap'}}>{rid}</td>
              <td style={{padding: '6px 8px', borderBottom: '1px solid var(--sr-border-subtle)'}}>{what}</td>
              <td style={{padding: '6px 8px', borderBottom: '1px solid var(--sr-border-subtle)', whiteSpace: 'nowrap'}}><StatusMark state={MARK[state]} detail={STATE[state]} /></td>
              <td style={{padding: '6px 8px', borderBottom: '1px solid var(--sr-border-subtle)', color: 'var(--sr-text-secondary)'}}>{note}</td>
            </tr>))}
        </tbody>
      </table>
      {surface.waits.length ? (
        <>
          <h3 style={{margin: '16px 0 4px', fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--sr-text-secondary)'}}>{gettext('Waits on')}</h3>
          <ul style={{margin: 0}}>{surface.waits.map((w) => <li key={w}>{w}</li>)}</ul>
        </>) : <p style={{margin: '16px 0 0'}}>{gettext('It does not wait on another team, so it can be built now.')}</p>}
      {actions ? <div style={{marginTop: 16, display: 'flex', gap: 8}}>{actions}</div> : null}
      <div style={{marginTop: 16}}><Button onClick={onHome}>{gettext('Back to Home')}</Button></div>
    </Box>
  );
}

StatusPage.propTypes = {surface: PropTypes.object, testId: PropTypes.string, onHome: PropTypes.func.isRequired, actions: PropTypes.node};
