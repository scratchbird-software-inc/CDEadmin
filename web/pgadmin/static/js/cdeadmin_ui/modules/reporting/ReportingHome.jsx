/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Reporting Home (docs/UI_HOME_DESIGNS.md, mockup reporting/00-home.html): report drafts, reports awaiting sign-off, what the person last worked on, the five standard
// templates as the way to start, template design status (WIP, DRAFT, PENDING, APPROVED), schedules and the delivery rule. Everything is read from the report store.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from '../../shell/home/HomePage';
import {reportSelection} from './reportSelection';
import {REPORT_STATUS_WORDS} from './reportModel';

const day = (stamp) => stamp || '';

export default function ReportingHome({client, canEdit, onChanged}) {
  const load = useCallback(async () => {
    const [templates, reports, schedules, delivery] = await Promise.all([
      client.list(), client.reports(), client.schedules ? client.schedules().catch(() => null) : null, client.delivery ? client.delivery().catch(() => null) : null]);
    const t = templates.items || [];
    const r = (reports && reports.items) || [];
    const tCount = (s) => t.filter((x) => x.status === s).length;
    const drafts = r.filter((x) => x.status === 'WIP' || x.status === 'DRAFT');
    const pending = r.filter((x) => x.status === 'PENDING');
    const sched = (schedules && schedules.items) || [];
    const openReport = (id) => reportSelection.set({tab: 'reports', reportId: id});
    const openTemplate = (id) => reportSelection.set({tab: 'templates', templateId: id});
    const mine = [...r.map((x) => ({id: `r${x.id}`, label: x.name, detail: `${gettext('report')} · ${REPORT_STATUS_WORDS[x.status] || x.status}`, at: x.updated_at, onOpen: () => openReport(x.id)})),
      ...t.map((x) => ({id: `t${x.id}`, label: x.name, detail: `${gettext('template')} · ${REPORT_STATUS_WORDS[x.status] || x.status}`, at: x.updated_at, onOpen: () => openTemplate(x.id)}))]
      .sort((a, b) => String(b.at).localeCompare(String(a.at))).slice(0, 5).map((x) => ({...x, when: day(x.at)}));
    const attention = [
      ...pending.map((x) => ({id: `p${x.id}`, label: `${x.name} ${gettext('awaits sign-off')}`, detail: `${x.approvals.done} ${gettext('of')} ${x.approvals.total}`, severity: 'warning', when: day(x.updated_at), onOpen: () => openReport(x.id)})),
      ...r.filter((x) => x.conflicts).map((x) => ({id: `c${x.id}`, label: `${x.name}: ${x.conflicts} ${gettext('conflict(s) to resolve')}`, severity: 'warning', onOpen: () => openReport(x.id)})),
      ...t.filter((x) => x.status === 'PENDING').map((x) => ({id: `tp${x.id}`, label: `${gettext('Template')} ${x.name} ${gettext('awaits approval')}`, detail: 'PENDING', severity: 'warning', onOpen: () => openTemplate(x.id)})),
    ];
    return {
      glance: [
        {id: 'drafts', value: drafts.length, label: gettext('Report drafts')}, {id: 'wip', value: tCount('WIP'), label: gettext('Templates in WIP')},
        {id: 'signoff', value: pending.length, label: gettext('Awaiting sign-off'), tone: pending.length ? 'warn' : 'neutral'},
        {id: 'sched', value: sched.length, label: gettext('Scheduled')}, {id: 'approved', value: r.filter((x) => x.status === 'APPROVED').length, label: gettext('Approved reports'), tone: 'ok'},
        {id: 'sends', value: 0, unknown: true, label: gettext('Failed sends')},
      ],
      recent: mine, attention,
      panels: [
        {id: 'design', title: gettext('Template design status'), note: `${t.length} ${gettext('templates')}`, bar: [
          {label: 'APPROVED', value: tCount('APPROVED'), color: '#2e7d32'}, {label: 'PENDING', value: tCount('PENDING'), color: '#b45309'},
          {label: 'DRAFT', value: tCount('DRAFT'), color: '#6b7280'}, {label: 'WIP', value: tCount('WIP'), color: '#9ca3af'}], empty: gettext('No templates yet.')},
        {id: 'sched', title: gettext('Scheduled'), lines: sched.slice(0, 4).map((s) => ({id: s.id, label: s.name, detail: s.next_run_at ? `${gettext('next')} ${s.next_run_at.slice(0, 16).replace('T', ' ')}` : (s.enabled ? '' : gettext('off'))})),
          empty: gettext('No schedules. A schedule makes a draft on a timetable and never sends by itself.')},
        {id: 'delivery', title: gettext('Delivery'), note: delivery && delivery.email && delivery.folder
          ? `${gettext('E-mail')}: ${delivery.email.enabled ? gettext('ON') : gettext('OFF')} · ${gettext('Folder')}: ${delivery.folder.enabled ? gettext('ON') : gettext('OFF')}. ${gettext('Sending is a separate, reviewed step.')}`
          : gettext('Delivery settings could not be read.')},
      ],
    };
  }, [client]);

  const copy = (key) => async () => {
    try { const made = await client.copyStandard(key, undefined); onChanged(); reportSelection.set({tab: 'templates', templateId: made.id}); } catch (e) { /* the Templates tab shows the host's reason when the person tries there */ reportSelection.set({tab: 'templates'}); }
  };
  const std = (key, label, hint) => ({id: key, label, hint, onClick: canEdit ? copy(key) : () => reportSelection.set({tab: 'templates'}), disabled: false});
  const start = [
    std('incident', gettext('Incident report'), gettext('timeline filled from what Studio saw')),
    std('access_review', gettext('Access review and evidence pack'), gettext('who has what, ready to sign')),
    std('asset_register', gettext('Asset register and expiries'), gettext('with renewals')),
    std('estate_summary', gettext('Estate summary for management'), gettext('one page')),
    std('availability_health', gettext('Availability and health'), gettext('by host, service or group')),
    {id: 'new-report', label: gettext('Make a report'), hint: gettext('from a template and the data you can read'), onClick: () => reportSelection.set({tab: 'reports'})},
  ];
  return <HomePage actionsInBar attentionFirst moduleId="reporting" title={gettext('Reporting')} load={load} start={start}
    empty={{panelsTitle: gettext('Templates, schedules and delivery'), recent: gettext('No recent reports or templates. Copy a standard template to begin.'), attention: gettext('Nothing awaits your sign-off.')}}
    learn={[{id: 'gen', label: gettext('Generated, edited, written'), hint: gettext('Every part of a report says whether Studio generated it, you edited it or you wrote it.')},
      {id: 'send', label: gettext('Nothing sends by itself'), hint: gettext('Sending is reviewed and needs the send permission; outward delivery is off until an administrator enables it.')}]} />;
}

ReportingHome.propTypes = {client: PropTypes.object.isRequired, canEdit: PropTypes.bool, onChanged: PropTypes.func.isRequired};
