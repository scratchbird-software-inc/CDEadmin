/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Two panels shown above the designer of a saved template: the standard-template update (docs/REPORTING.md RP-D13, RP-D27: a copy shows "newer standard version
// available" and a block-by-block choice, nothing merges by itself) and Git (save this template to the local templates repository, list its commits, bring one back as a new
// work-in-progress template).

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {Select} from '../../primitives/Choice';
import {reportError} from './reportClient';
import {reportSelection} from './reportSelection';

const STATUS_WORDS = {
  unchanged: gettext('Same as when you copied it'), changed_by_standard: gettext('Changed in the standard (taken unless you keep yours)'), changed_by_you: gettext('Changed by you only'),
  both_changed: gettext('Changed in both: choose'), added: gettext('New in the standard'), removed_by_standard: gettext('Removed from the standard: choose'), removed_by_you: gettext('You removed it: choose'),
};
const NEED = ['both_changed', 'removed_by_standard', 'removed_by_you'];
const CHOICES = [{value: 'keep_mine', label: gettext('Keep mine')}, {value: 'take_new', label: gettext('Take the new one')}, {value: 'show_both', label: gettext('Show both')}];

export function StandardUpdate({client, templateId, can, onChanged}) {
  const [plan, setPlan] = useState(null);
  const [open, setOpen] = useState(false);
  const [choices, setChoices] = useState({});
  const [message, setMessage] = useState(null);
  useEffect(() => {
    let live = true;
    if (typeof client.updatePlan !== 'function') return undefined;
    client.updatePlan(templateId).then((p) => { if (live) setPlan(p); }).catch(() => {});
    return () => { live = false; };
  }, [client, templateId]);
  if (!plan || !plan.available) return null;
  const rows = plan.blocks.filter((r) => r.status !== 'unchanged');
  const missing = rows.filter((r) => NEED.includes(r.status) && !choices[r.id]);
  const apply = async () => {
    setMessage(null);
    try { const current = await client.get(templateId); await client.applyUpdate(templateId, choices, current.revision); setOpen(false); onChanged(); } catch (e) { setMessage(reportError(e).message); }
  };
  return (
    <Box role="region" aria-label={gettext('Standard template update')} sx={{padding: 1, border: '1px solid #6b7280', margin: 1}}>
      <Stack sx={{gap: 1}}>
        <div>{gettext('A newer standard version is available')} ({gettext('version')} {plan.from_version} {gettext('to')} {plan.to_version}). {gettext('Nothing changes until you choose.')}</div>
        {can ? <Button onClick={() => setOpen(!open)}>{open ? gettext('Hide the differences') : gettext('Compare block by block')}</Button> : null}
        {open ? (
          <Stack sx={{gap: 1}}>
            <ul aria-label={gettext('Differences')} style={{margin: 0}}>
              {rows.map((r) => (
                <li key={r.id}>
                  <strong>{r.type} {r.id}</strong>: {STATUS_WORDS[r.status]}
                  {NEED.includes(r.status) || r.status === 'changed_by_standard' ? (
                    <Select label={`${gettext('Choice for')} ${r.id}`} value={choices[r.id] || ''} options={[{value: '', label: r.status === 'changed_by_standard' ? gettext('Take the new one') : gettext('Choose')}, ...CHOICES]}
                      onChange={(v) => setChoices((c) => ({...c, [r.id]: v}))} />) : null}
                </li>))}
            </ul>
            {missing.length ? <div role="status">{gettext('Choose for')} {missing.length} {gettext('block(s) before applying.')}</div> : null}
            {message ? <div role="alert">{message}</div> : null}
            <Button intent="primary" disabled={missing.length > 0} onClick={apply}>{gettext('Apply my choices')}</Button>
          </Stack>) : null}
      </Stack>
    </Box>
  );
}
StandardUpdate.propTypes = {client: PropTypes.object.isRequired, templateId: PropTypes.string.isRequired, can: PropTypes.bool, onChanged: PropTypes.func.isRequired};

export function TemplateGit({client, templateId, can, onChanged}) {
  const [items, setItems] = useState(null);
  const [message, setMessage] = useState(null);
  const [note, setNote] = useState(null);
  const load = useCallback(async () => {
    try { setItems((await client.gitHistory(templateId)).items); } catch (e) { setMessage(reportError(e).message); }
  }, [client, templateId]);
  useEffect(() => { if (typeof client.gitHistory === 'function') load(); }, [client, load]);
  if (items === null) return null;
  const save = async () => {
    setMessage(null); setNote(null);
    try { const out = await client.gitSave(templateId); setNote(out.state === 'unchanged' ? gettext('Nothing has changed since the last commit.') : gettext('Saved to Git.')); await load(); } catch (e) { setMessage(reportError(e).message); }
  };
  const restore = async (commit) => {
    setMessage(null);
    try { const made = await client.gitLoad(templateId, commit, undefined); onChanged(); reportSelection.set({templateId: made.id}); } catch (e) { setMessage(reportError(e).message); }
  };
  return (
    <Box role="region" aria-label={gettext('Templates in Git')} sx={{padding: 1, margin: 1}}>
      <Stack sx={{gap: 1}}>
        <strong>{gettext('Git')}</strong>
        <div>{gettext('Templates are kept in a local repository; nothing is pushed anywhere from here.')}</div>
        {can ? <Button onClick={save}>{gettext('Save this template to Git')}</Button> : null}
        {note ? <div role="status">{note}</div> : null}
        {message ? <div role="alert">{message}</div> : null}
        {items.length === 0 ? <div>{gettext('This template has no commits yet.')}</div> : (
          <ul aria-label={gettext('Commits')} style={{margin: 0}}>
            {items.map((h) => (
              <li key={h.commit}>{h.at}: {h.subject} ({h.author}){' '}
                {can ? <Button aria-label={`${gettext('Bring back')} ${h.commit.slice(0, 7)} ${gettext('as a new template')}`} onClick={() => restore(h.commit)}>{gettext('Bring back as a new template')}</Button> : null}</li>))}
          </ul>)}
      </Stack>
    </Box>
  );
}
TemplateGit.propTypes = {client: PropTypes.object.isRequired, templateId: PropTypes.string.isRequired, can: PropTypes.bool, onChanged: PropTypes.func.isRequired};
