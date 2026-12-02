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

export function DisplayView({client, jobId, display, refreshKey = 0, filters = {}, height = 360, selectedMark = '', onMark = null, onDrill = null}) {
  const [doc, setDoc] = useState(null);
  const [error, setError] = useState('');
  const designClient = useMemo(() => new DesignStoreClient(), []);

  useEffect(() => {
    let live = true;
    setDoc(null);
    setError('');
    client.displayDdn(jobId, display.name, filters).then((data) => { if (live) setDoc(data); })
      .catch((e) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [client, jobId, display.name, display.chart_type, JSON.stringify(display.mapping), JSON.stringify(display.aggregate), JSON.stringify(display.options), JSON.stringify(filters), refreshKey]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <Banner status="error">{error}</Banner>;
  if (!doc) return <Box sx={{fontSize: '0.8125rem'}}>{gettext('Loading…')}</Box>;
  return (
    <Box>
      {doc.stale && <Banner status="warning">{gettext('The data is stale: its last refresh failed or is older than the stale limit.')}</Banner>}
      <Box sx={{height, border: '1px solid var(--sr-border-subtle)'}}>
        <DDNViewerSurface files={{'display.ddn': doc.ddn_text}} entry="display.ddn" view="display_view" client={designClient}
          showViewSelector={false} canvasMinHeight={0}
          onSelectMark={onMark && doc.category ? (m) => onMark({column: doc.category, value: m.label}) : undefined} selectedMark={selectedMark} />
      </Box>
      <Box sx={{fontSize: '0.75rem', color: 'var(--sr-text-muted)', mt: 0.5, display: 'flex', gap: 1, alignItems: 'center'}}>
        <span>{`${doc.row_count} ${gettext('rows')}`}</span>
        {onDrill && <button type="button" onClick={() => onDrill({display, category: doc.category})} style={{border: 'none', background: 'transparent', cursor: 'pointer', textDecoration: 'underline', color: 'inherit'}}>{gettext('Show rows')}</button>}
      </Box>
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
  selectedMark: PropTypes.string,
  onMark: PropTypes.func,
  onDrill: PropTypes.func,
};
