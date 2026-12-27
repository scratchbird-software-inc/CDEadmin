/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Reporting right drawer (docs/UI_REPORTING_SCREENS.md decision 9): Sources, with their as-of times, and the facts of the report open and of the part chosen; or the facts of the
// template open and of the block chosen. Read-only: what a part or block is made from is shown here and changed on the page. A source is shown with its as-of time; whether newer
// data exists is not known to the report, so no "newer data" state is claimed.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {ReportClient} from './reportClient';
import {useReportSelection} from './reportSelection';
import {MARKS, REPORT_STATUS_WORDS, partMark} from './reportModel';
import {BLOCK_LABELS, STATUS_WORDS, locateBlock, blockAt} from './templateModel';

const Heading = ({children}) => <Box component="h4" sx={{margin: '12px 0 4px', fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.04em', opacity: 0.75}}>{children}</Box>;
Heading.propTypes = {children: PropTypes.node};
const Facts = ({rows}) => (
  <Box component="dl" sx={{display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '2px 12px', margin: 0}}>
    {rows.map(([label, value]) => (<Box key={label} sx={{display: 'contents'}}><dt style={{opacity: 0.75}}>{label}</dt><dd style={{margin: 0}}>{value}</dd></Box>))}
  </Box>);
Facts.propTypes = {rows: PropTypes.array.isRequired};

function ReportFacts({report, partKey}) {
  const parts = report.parts || [];
  const sources = [];
  parts.forEach((p) => { if (p.source && !sources.some((x) => x.source === p.source && x.as_of === p.as_of)) sources.push({source: p.source, as_of: p.as_of}); });
  const chosen = parts.find((p) => p.key === partKey);
  return (
    <>
      <Heading>{gettext('Sources and as-of times')}</Heading>
      {sources.length ? (
        <Box component="table" aria-label={gettext('Sources')} sx={{borderCollapse: 'collapse', width: '100%'}}>
          <thead><tr><th scope="col" style={{textAlign: 'left'}}>{gettext('Source')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('As of')}</th></tr></thead>
          <tbody>{sources.map((x) => <tr key={`${x.source}|${x.as_of}`}><td>{x.source}</td><td>{x.as_of || gettext('unknown')}</td></tr>)}</tbody>
        </Box>) : <div>{gettext('This report reads no source.')}</div>}
      <Heading>{gettext('This report')}</Heading>
      <Facts rows={[[gettext('Status'), REPORT_STATUS_WORDS[report.status] || report.status], [gettext('Version'), String(report.version)], [gettext('Template version'), String(report.template_version)],
        [gettext('Data as of'), report.as_of || ''], [gettext('Your edits'), String(parts.filter((p) => partMark(p) !== 'generated').length)],
        [gettext('Waiting for you'), String(report.unfilled_prompts || 0)], [gettext('Gaps'), String(parts.filter((p) => p.kind === 'gap' || p.kind === 'chart_unavailable').length)],
        [gettext('Sensitive parts'), String(parts.filter((p) => p.sensitive).length)]]} />
      <Heading>{gettext('Chosen part')}</Heading>
      {chosen ? <Facts rows={[[gettext('Made'), MARKS[partMark(chosen)]], [gettext('Kind'), chosen.kind.replace('_', ' ')], [gettext('Source'), chosen.source || gettext('none')],
        [gettext('As of'), chosen.as_of || gettext('unknown')], [gettext('Sensitive'), chosen.sensitive ? gettext('yes') : gettext('no')]]} />
        : <div style={{opacity: 0.8}}>{gettext('Choosing a part shows its source here; the line above it names how it was made.')}</div>}
    </>);
}
ReportFacts.propTypes = {report: PropTypes.object.isRequired, partKey: PropTypes.string};

function TemplateFacts({record, blockId}) {
  const template = record.template || {};
  const where = blockId ? locateBlock(template.blocks || [], blockId) : null;
  const block = where ? blockAt(template.blocks, where.path) : null;
  return (
    <>
      <Heading>{gettext('This template')}</Heading>
      <Facts rows={[[gettext('Status'), STATUS_WORDS[record.status] || record.status], [gettext('Version'), String(record.version)], [gettext('Blocks'), String((template.blocks || []).length)],
        [gettext('Questions asked'), String((template.parameters || []).length)], [gettext('Sample data'), String(Object.keys(template.samples || {}).length)]]} />
      <Heading>{gettext('Chosen block')}</Heading>
      {block ? <Facts rows={[[gettext('Kind'), BLOCK_LABELS[block.type] || block.type], [gettext('Position'), `${where.index + 1} ${gettext('of')} ${where.count}`],
        [gettext('Sensitive'), block.sensitive ? gettext('yes') : gettext('no')], ...(block.source ? [[gettext('Source'), JSON.stringify(block.source)]] : [])]} />
        : <div style={{opacity: 0.8}}>{gettext('Click a block\'s title to choose it; its properties are edited in the block.')}</div>}
    </>);
}
TemplateFacts.propTypes = {record: PropTypes.object.isRequired, blockId: PropTypes.string};

export default function ReportRightDrawer({client}) {
  const reports = useMemo(() => client || new ReportClient(), [client]);
  const selection = useReportSelection();
  const [report, setReport] = useState(null);
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);
  const reportId = selection.tab === 'reports' ? selection.reportId : null;
  const templateId = selection.tab === 'templates' ? selection.templateId : null;
  useEffect(() => {
    let live = true;
    setReport(null);
    if (reportId) reports.report(reportId).then((r) => { if (live) { setReport(r); setError(null); } }).catch((e) => { if (live) setError(String(e && e.message || e)); });
    return () => { live = false; };
  }, [reports, reportId, selection.changes]);
  useEffect(() => {
    let live = true;
    setRecord(null);
    if (templateId) reports.get(templateId).then((r) => { if (live) { setRecord(r); setError(null); } }).catch((e) => { if (live) setError(String(e && e.message || e)); });
    return () => { live = false; };
  }, [reports, templateId, selection.changes]);
  return (
    <Box data-testid="report-right-drawer" aria-label={reportId ? gettext('Sources') : gettext('Properties')} sx={{padding: '8px 12px'}}>
      {report ? <ReportFacts report={report} partKey={selection.partKey} /> : null}
      {record ? <TemplateFacts record={record} blockId={selection.blockId} /> : null}
      {!report && !record ? <div style={{opacity: 0.8}}>{gettext('Open a report to see its sources, or a template to see its blocks.')}</div> : null}
      {error ? <div role="alert">{error}</div> : null}
    </Box>
  );
}
ReportRightDrawer.propTypes = {client: PropTypes.object};
