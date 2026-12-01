/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Drill-through from a dashboard card: the rows under the card, not grouped, under the full active filter context (dashboard filters,
 * every cross filter and the card's own selected mark). Read-only; nothing is changed.
 */

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem', whiteSpace: 'nowrap'};

export function DrillDialog({open, display, result, error = '', onClose}) {
  const applied = Object.entries(result?.applied || {});
  return (
    <Dialog open={open} title={`${gettext('Rows')}: ${display?.title || display?.name || ''}`} size="large" validationError={error} onClose={onClose}
      actions={<Button onClick={onClose}>{gettext('Close')}</Button>}>
      {!result && !error && <Box sx={{fontSize: '0.8125rem'}}>{gettext('Loading…')}</Box>}
      {result && (
        <>
          <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap', mb: 1, fontSize: '0.75rem'}} aria-label={gettext('Filters carried over')}>
            {applied.length === 0 && <span>{gettext('No filter is active: all rows.')}</span>}
            {applied.map(([column, values]) => (
              <span key={column} style={{padding: '2px 8px', borderRadius: 12, background: 'var(--sr-selection, #dbeafe)'}}>{`${column} = ${values.join(', ')}`}</span>
            ))}
          </Box>
          {result.ignored.length > 0 && <Banner status="warning">{`${gettext('Not carried over (no such column here)')}: ${result.ignored.join(', ')}`}</Banner>}
          {(result.warnings || []).map((w, i) => <Banner key={i} status="warning">{w.message}</Banner>)}
          <Box sx={{fontSize: '0.8125rem', mb: 0.5}}>
            {result.truncated ? `${gettext('First')} ${result.rows.length} ${gettext('of')} ${result.row_count} ${gettext('rows')}` : `${result.row_count} ${gettext('rows')}`}
          </Box>
          <Box sx={{overflow: 'auto', maxHeight: 360, border: '1px solid var(--sr-border-subtle)'}}>
            <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
              <thead><tr>{result.columns.map((c) => <th key={c} style={cell}>{c}</th>)}</tr></thead>
              <tbody>{result.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} style={cell}>{v === null || v === undefined ? '' : String(v)}</td>)}</tr>)}</tbody>
            </Box>
          </Box>
        </>
      )}
    </Dialog>
  );
}

DrillDialog.propTypes = {
  open: PropTypes.bool, display: PropTypes.object, result: PropTypes.object, error: PropTypes.string, onClose: PropTypes.func.isRequired,
};
