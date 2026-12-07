/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Report Navigator (docs/REPORTING.md section 4): the Reporting module's left drawer. It lists the templates with their status; reports, schedules
// and delivery profiles are added when their screens exist, and a node with no screen behind it is not shown.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Box} from '../../primitives/Layout';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {ReportClient, reportError} from './reportClient';
import {useReportSelection, reportSelection} from './reportSelection';
import {STATUS_WORDS} from './templateModel';

export default function ReportNavigator({client}) {
  const reports = useMemo(() => client || new ReportClient(), [client]);
  const selection = useReportSelection();
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    let live = true;
    reports.list().then((answer) => { if (live) { setItems(answer.items); setError(null); } }).catch((e) => { if (live) setError(reportError(e).message); });
    return () => { live = false; };
  }, [reports, selection.changes]);

  return (
    <Box role="tree" aria-label="Report Navigator" data-testid="report-navigator">
      <TreeRow level={1} label="Templates" expandable expanded={open} onToggle={() => setOpen(!open)}
        selected={selection.tab === 'templates' && !selection.templateId} trailing={String(items.length)}
        onSelect={() => reportSelection.set({tab: 'templates', templateId: null})} />
      {open ? items.map((item) => (
        <TreeRow key={item.id} level={2} label={item.name} trailing={`${STATUS_WORDS[item.status] || item.status} v${item.version}`}
          selected={selection.templateId === item.id} onSelect={() => reportSelection.set({templateId: item.id, tab: 'templates'})}
          onOpen={() => reportSelection.set({templateId: item.id, tab: 'templates'})} />
      )) : null}
      {error ? <div role="alert" style={{padding: 8}}>{error}</div> : null}
    </Box>
  );
}

ReportNavigator.propTypes = {client: PropTypes.object};
