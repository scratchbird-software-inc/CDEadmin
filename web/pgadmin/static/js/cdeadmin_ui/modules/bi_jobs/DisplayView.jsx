/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Draws a display with the shared DDN viewer. The server builds the DDN document from the datasource's current rows; the viewer
 * compiles and draws it, so a job's displays use the same underlying viewer as every other module.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from './BiBox';
import {Banner} from '../../feedback/Indicators';
import {DDNViewerSurface} from '../../integrations/ddn/DDNViewerSurface';
import {DesignStoreClient} from '../../integrations/ddn/sharedDesignLibrary';
import {downloadBundle} from './jobModel';

export function DisplayView({client, jobId, display, refreshKey = 0, filters = {}, height = 360, selectedMark = '', onMark = null, onDrill = null, compact = false}) {
  const [doc, setDoc] = useState(null);
  const [error, setError] = useState('');
  const [table, setTable] = useState(null);
  const [note, setNote] = useState('');
  const designClient = useMemo(() => new DesignStoreClient(), []);

  useEffect(() => {
    let live = true;
    setDoc(null);
    setError('');
    client.displayDdn(jobId, display.name, filters).then((data) => { if (live) setDoc(data); })
      .catch((e) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [client, jobId, display.name, display.chart_type, JSON.stringify(display.mapping), JSON.stringify(display.aggregate), JSON.stringify(display.options), JSON.stringify(filters), refreshKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const exports = display.result_policy?.export?.allowed ? display.result_policy.export.formats : [];
  const showTable = async () => {
    if (table) { setTable(null); return; }
    try {
      setTable(await client.displayDetail(jobId, display.name, filters, 200));
    } catch (e) {
      setNote(e.message);
    }
  };
  const exportAs = async (format) => {
    setNote('');
    try {
      const file = await client.exportDisplay(jobId, display.name, format, filters);
      downloadBundle({...file, media_type: file.mime});
    } catch (e) {
      setNote(e.message);
    }
  };

  if (error) return <Banner status="error">{error}</Banner>;
  if (!doc) return <Box sx={{fontSize: '0.8125rem'}}>{gettext('Loading…')}</Box>;
  return (
    <Box>
      {doc.stale && <Banner status="warning">{gettext('The data is stale: its last refresh failed or is older than the stale limit.')}</Banner>}
      <Box sx={{height, border: '1px solid var(--sr-border-subtle)'}}>
        <DDNViewerSurface files={{'display.ddn': doc.ddn_text}} entry="display.ddn" view={doc.scene?.view_id} initialScene={doc.scene} client={designClient}
          showViewSelector={false} canvasMinHeight={0} compact={compact}
          onSelectMark={onMark && doc.category ? (m) => onMark({column: doc.category, value: m.label}) : undefined} selectedMark={selectedMark} />
      </Box>
      <Box sx={{fontSize: '0.75rem', color: 'var(--sr-text-muted)', mt: 0.5, display: 'flex', gap: 1, alignItems: 'center'}}>
        <span>{`${doc.row_count} ${gettext('rows')}`}</span>
        <button type="button" aria-pressed={Boolean(table)} onClick={showTable} style={{border: 'none', background: 'transparent', cursor: 'pointer', textDecoration: 'underline', color: 'inherit'}}>
          {table ? gettext('Hide the data table') : gettext('Show as a data table')}
        </button>
        {exports.map((f) => (
          <button key={f} type="button" aria-label={`${gettext('Export as')} ${f}`} onClick={() => exportAs(f)}
            style={{border: 'none', background: 'transparent', cursor: 'pointer', textDecoration: 'underline', color: 'inherit'}}>{`${gettext('Export')} ${f}`}</button>
        ))}
        {onDrill && <button type="button" onClick={() => onDrill({display, category: doc.category})} style={{border: 'none', background: 'transparent', cursor: 'pointer', textDecoration: 'underline', color: 'inherit'}}>{gettext('Show rows')}</button>}
      </Box>
      {note && <Banner status="warning" onClose={() => setNote('')}>{note}</Banner>}
      {table && (
        <Box sx={{overflow: 'auto', maxHeight: 220, mt: 0.5}}>
          <Box component="table" aria-label={`${display.title || display.name}: ${gettext('data table')}`} sx={{width: '100%', borderCollapse: 'collapse', fontSize: '0.75rem'}}>
            <caption style={{textAlign: 'left'}}>{`${table.row_count} ${gettext('rows')}${table.truncated ? ` (${gettext('first')} ${table.rows.length})` : ''}`}</caption>
            <thead><tr>{table.columns.map((c) => <th key={c} scope="col" style={{textAlign: 'left', borderBottom: '1px solid var(--sr-border-subtle)'}}>{c}</th>)}</tr></thead>
            <tbody>{table.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v === null || v === undefined ? '' : String(v)}</td>)}</tr>)}</tbody>
          </Box>
        </Box>
      )}
    </Box>
  );
}

DisplayView.propTypes = {
  client: PropTypes.object.isRequired,
  jobId: PropTypes.string.isRequired,
  display: PropTypes.object.isRequired,
  refreshKey: PropTypes.number,
  filters: PropTypes.object,
  height: PropTypes.number,
  compact: PropTypes.bool,
  selectedMark: PropTypes.string,
  onMark: PropTypes.func,
  onDrill: PropTypes.func,
};
