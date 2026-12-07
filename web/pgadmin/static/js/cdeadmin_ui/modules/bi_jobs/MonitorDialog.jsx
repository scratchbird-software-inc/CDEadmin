/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The Analytics Monitor (docs/ANALYTICS_MODULE.md AN-MON-01, AN-LIB-20; mockup 31): the usage and health of Analytics itself, for the signed-in person.
 * Refresh state with Retry, the queue of what runs next with Pause and Resume of a delivery, delivery failures, and the trash and result
 * allowances. The host reads and decides (bi_jobs/monitor.py); Retry, Pause and Resume call the routes that already check permission, so a
 * person who may not change a thing gets the host's refusal. Infrastructure monitoring is Health Reporter's.
 */

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const TABS = [['refresh', () => gettext('Refresh state')], ['queue', () => gettext('Schedules')], ['failures', () => gettext('Delivery')], ['allowance', () => gettext('Allowance')]];
const WINDOWS = [['24h', () => gettext('Last 24 h')], ['7d', () => gettext('Last 7 days')]];

export function megabytes(bytes) {
  const mb = bytes / (1024 * 1024);
  return mb >= 10 ? `${Math.round(mb)} MB` : `${mb.toFixed(1)} MB`;
}
const percent = (used, limit) => (limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0);
const when = (iso) => (iso ? iso.replace('T', ' ').slice(0, 16) : gettext('not yet'));

function Table({label, heads, children}) {
  return (
    <Box component="table" aria-label={label} sx={{width: '100%', borderCollapse: 'collapse'}}>
      <thead><tr>{heads.map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </Box>
  );
}
Table.propTypes = {label: PropTypes.string.isRequired, heads: PropTypes.array.isRequired, children: PropTypes.node};

function Meter({label, used, limit}) {
  const pct = percent(used, limit);
  return (
    <Box>
      <Box sx={{display: 'flex', justifyContent: 'space-between'}}><span>{label}</span><span>{`${megabytes(used)} of ${megabytes(limit)} (${pct}%)`}</span></Box>
      <Box role="progressbar" aria-label={label} aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}
        sx={{height: 8, background: 'var(--sr-border-subtle)', borderRadius: 4}}>
        <Box sx={{width: `${pct}%`, height: '100%', background: pct >= 90 ? 'var(--sr-warning)' : 'var(--sr-success)', borderRadius: 4}} />
      </Box>
    </Box>
  );
}
Meter.propTypes = {label: PropTypes.string.isRequired, used: PropTypes.number.isRequired, limit: PropTypes.number.isRequired};

export function MonitorDialog({open, client, onClose, start = 'refresh'}) {
  const [tab, setTab] = useState(start);
  const [window, setWindow] = useState('24h');
  const [data, setData] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (span) => {
    try { setData(await client.monitor(span)); } catch (e) { setMessage({kind: 'error', text: e.message}); }
  }, [client]);
  useEffect(() => { if (open) { setTab(start); setMessage(null); load(window); } }, [open, window]);

  const act = async (work, ok) => {
    setBusy(true); setMessage(null);
    try { await work(); if (ok) setMessage({kind: 'info', text: ok}); } catch (e) { setMessage({kind: 'error', text: e.message}); }
    setBusy(false);
    load(window);
  };

  const counts = data?.counts;
  return (
    <Dialog open={open} title={gettext('Analytics Monitor')} size="large" onClose={onClose}
      actions={<><Button onClick={() => load(window)} disabled={busy}>{gettext('Refresh')}</Button><Button intent="primary" onClick={onClose}>{gettext('Close')}</Button></>}>
      <Stack gap="standard">
        <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label={gettext('Period')} value={window} options={WINDOWS.map(([value, label]) => ({value, label: label()}))} onChange={setWindow} />
          {counts ? (
            <Box sx={{display: 'flex', gap: 3}} aria-label={gettext('Summary')}>
              <span>{`${gettext('Refreshes')} ${counts.refreshes}`}</span>
              <span>{`${gettext('Failed')} ${counts.failed}`}</span>
              <span>{`${gettext('Deliveries')} ${counts.deliveries}`}</span>
              <span>{`${gettext('Devices online')} ${counts.devices_online} / ${counts.devices_total}`}</span>
            </Box>) : null}
        </Box>
        {message ? <Banner status={message.kind === 'error' ? 'error' : 'info'}>{message.text}</Banner> : null}
        <Box role="tablist" aria-label={gettext('Monitor')} sx={{display: 'flex', gap: 1}}>
          {TABS.map(([id, label]) => (
            <Button key={id} role="tab" aria-selected={tab === id} intent={tab === id ? 'primary' : 'neutral'} onClick={() => setTab(id)}>{label()}</Button>))}
        </Box>
        {!data ? <Box sx={hint}>{gettext('Loading...')}</Box> : null}

        {data && tab === 'refresh' ? (
          data.refresh.length === 0 ? <Banner status="info">{gettext('No job of yours has a cached datasource yet.')}</Banner> : (
            <Table label={gettext('Refresh state')} heads={[gettext('Job'), gettext('Datasource'), gettext('Trigger'), gettext('Last'), gettext('State'), '']}>
              {data.refresh.map((row) => (
                <tr key={`${row.job_id}:${row.datasource}`}>
                  <td style={cell}>{row.job}</td><td style={cell}>{row.datasource}</td><td style={cell}>{row.trigger}</td>
                  <td style={cell}>{when(row.last_refresh_at)}</td>
                  <td style={cell}>
                    {row.state === 'stale' || row.state === 'failed' ? `${row.state}${row.error ? `: ${row.error}` : ''}` : row.state}
                    {row.rows != null && row.state === 'current' ? ` · ${row.rows} ${gettext('rows')}` : ''}
                  </td>
                  <td style={cell}>
                    {row.state === 'stale' || row.state === 'failed' || row.state === 'never refreshed' ? (
                      <Button aria-label={`${gettext('Retry')} ${row.job} ${row.datasource}`} disabled={busy}
                        onClick={() => act(() => client.refresh(row.job_id, row.datasource), gettext('The refresh was started.'))}>{gettext('Retry')}</Button>) : null}
                  </td>
                </tr>))}
            </Table>)) : null}

        {data && tab === 'queue' ? (
          data.queue.length === 0 ? <Banner status="info">{gettext('Nothing is scheduled.')}</Banner> : (
            <Table label={gettext('Queue')} heads={[gettext('Kind'), gettext('Job'), gettext('Item'), gettext('Next'), gettext('State'), '']}>
              {data.queue.map((row) => {
                const paused = String(row.state).startsWith('paused');
                return (
                  <tr key={`${row.kind}:${row.delivery_id || row.item}:${row.job_id}`}>
                    <td style={cell}>{row.kind === 'refresh' ? gettext('Refresh') : gettext('Delivery')}</td><td style={cell}>{row.job}</td><td style={cell}>{row.item}</td>
                    <td style={cell}>{when(row.next_at)}</td><td style={cell}>{row.state}</td>
                    <td style={cell}>
                      {row.delivery_id ? (
                        <Button aria-label={`${paused ? gettext('Resume') : gettext('Pause')} ${row.item}`} disabled={busy}
                          onClick={() => act(() => client.deliveryAction(row.delivery_id, paused ? 'resume' : 'pause'))}>{paused ? gettext('Resume') : gettext('Pause')}</Button>) : null}
                    </td>
                  </tr>);
              })}
            </Table>)) : null}

        {data && tab === 'failures' ? (
          data.failures.length === 0 ? <Banner status="info">{gettext('No delivery failed in this period.')}</Banner> : (
            <Table label={gettext('Delivery failures')} heads={[gettext('When'), gettext('Item'), gettext('Channel'), gettext('Reason')]}>
              {data.failures.map((row, i) => (
                <tr key={`${row.delivery_id}:${i}`}><td style={cell}>{when(row.at)}</td><td style={cell}>{`${row.item} (${row.job})`}</td><td style={cell}>{row.channel}</td><td style={cell}>{row.reason}</td></tr>))}
            </Table>)) : null}

        {data && tab === 'allowance' ? (
          <Stack gap="standard">
            <Meter label={gettext('Trash')} used={data.allowance.trash.used} limit={data.allowance.trash.limit} />
            <Meter label={gettext('Result sets')} used={data.allowance.results.used} limit={data.allowance.results.limit} />
            {!data.allowance.results.enforced ? <Box sx={hint}>{gettext('The result allowance is shown, not enforced: a refresh is not refused when it is used up. The administrator sets it (see Settings).')}</Box> : null}
          </Stack>) : null}
      </Stack>
    </Dialog>
  );
}
MonitorDialog.propTypes = {open: PropTypes.bool, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired, start: PropTypes.string};
