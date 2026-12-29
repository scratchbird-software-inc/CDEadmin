/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Reports tab (docs/REPORTING.md RP-RPT): the reports the person has made, and a form to make a new one from a template. A report is made from the data the person
// may read at that moment and says when; the template's parameters are asked for here. Nothing is sent by making one.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {reportError} from './reportClient';
import {reportSelection} from './reportSelection';
import {REPORT_STATUS_WORDS} from './reportModel';

function ParameterFields({parameters, values, onChange}) {
  return (
    <>
      {parameters.map((p) => (p.type === 'choice'
        ? <Select key={p.key} label={p.label} value={values[p.key] ?? p.default ?? ''} options={(p.choices || []).map((c) => ({value: c, label: c}))} onChange={(v) => onChange(p.key, v)} />
        : <TextField key={p.key} label={p.label + (p.required ? ` (${gettext('required')})` : '')} value={values[p.key] ?? p.default ?? ''}
          helperText={p.type === 'period' ? gettext('For example 2026-11-30 to 2026-12-06') : p.type === 'date' ? gettext('YYYY-MM-DD') : undefined} onChange={(event) => onChange(p.key, event.target.value)} />))}
    </>
  );
}
ParameterFields.propTypes = {parameters: PropTypes.array.isRequired, values: PropTypes.object.isRequired, onChange: PropTypes.func.isRequired};

export default function ReportsTab({client, templates, onChanged}) {
  const [items, setItems] = useState([]);
  const [templateId, setTemplateId] = useState('');
  const [template, setTemplate] = useState(null);
  const [values, setValues] = useState({});
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setItems((await client.reports()).items); } catch (e) { setMessage(reportError(e).message); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!templateId) { setTemplate(null); return undefined; }
    let live = true;
    client.get(templateId).then((t) => { if (live) { setTemplate(t.template); setValues({}); } }).catch((e) => { if (live) setMessage(reportError(e).message); });
    return () => { live = false; };
  }, [client, templateId]);

  const generate = async () => {
    setBusy(true); setMessage(null);
    try {
      const made = await client.generate(templateId, values);
      onChanged(); reportSelection.set({reportId: made.id});
    } catch (e) { setMessage(reportError(e).message); } finally { setBusy(false); }
  };

  return (
    <Box sx={{padding: 2}} data-testid="reports-tab">
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>{gettext('A report is made from a template and the data you can read now. It is kept with the time of its data, can be edited and signed off, and is sent only when you choose.')}</p>
        <Box component="section" aria-label={gettext('New report')} sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label={gettext('Template')} value={templateId} options={[{value: '', label: gettext('Choose a template')}, ...templates.map((t) => ({value: t.id, label: `${t.name} (${REPORT_STATUS_WORDS[t.status] || t.status})`}))]}
            onChange={setTemplateId} />
          {template ? <ParameterFields parameters={template.parameters} values={values} onChange={(k, v) => setValues((now) => ({...now, [k]: v}))} /> : null}
          <Button intent="primary" disabled={!templateId || busy} onClick={generate}>{gettext('Make the report')}</Button>
        </Box>
        {message ? <div role="alert">{message}</div> : null}
        {items.length === 0 ? <div>{gettext('No reports yet.')}</div> : (
          <table aria-label={gettext('Reports')} style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr>{[gettext('Name'), gettext('Status'), gettext('Version'), gettext('Data as of'), gettext('Sign-off'), gettext('Notes')].map((h) => <th key={h} scope="col" style={{textAlign: 'left'}}>{h}</th>)}<th scope="col" /></tr></thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td><td>{REPORT_STATUS_WORDS[r.status]}</td><td>{r.version}</td><td>{r.as_of}</td>
                  <td>{r.approvals.total ? `${r.approvals.done} ${gettext('of')} ${r.approvals.total}` : gettext('None needed')}</td>
                  <td>{[r.mixed ? gettext('edited') : '', r.conflicts ? `${r.conflicts} ${gettext('conflict(s)')}` : '', r.unfilled_prompts ? `${r.unfilled_prompts} ${gettext('to fill')}` : ''].filter(Boolean).join(', ')}</td>
                  <td><Button aria-label={`${gettext('Open')} ${r.name}`} onClick={() => reportSelection.set({reportId: r.id})}>{gettext('Open')}</Button></td>
                </tr>))}
            </tbody>
          </table>)}
      </Stack>
    </Box>
  );
}

ReportsTab.propTypes = {client: PropTypes.object.isRequired, templates: PropTypes.array.isRequired, onChanged: PropTypes.func.isRequired};
