/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Review and sign-off of a report (docs/REPORTING.md RP-D11, RP-D18): the approvers in order with their decision, the next one approves or asks for changes (a note is
// needed to ask), and an approver can be added to this report. The host decides who may sign; a refusal is shown as it is.

import {useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';

export default function SignOffPanel({client, report, busy, run}) {
  const [note, setNote] = useState('');
  const [name, setName] = useState('');
  const [role, setRole] = useState('');
  const entries = report.signoff || [];
  if (entries.length === 0 && report.status !== 'DRAFT' && report.status !== 'WIP') return null;
  const waiting = report.status === 'PENDING';
  return (
    <Box component="section" aria-label={gettext('Sign-off')} sx={{borderTop: '1px solid #9ca3af', paddingTop: 1}}>
      <Stack sx={{gap: 1}}>
        <strong>{gettext('Sign-off')}</strong>
        {entries.length === 0 ? <div>{gettext('No approver is named, so this report needs no sign-off.')}</div> : (
          <ol aria-label={gettext('Approvers')} style={{margin: 0}}>
            {entries.map((e) => (
              <li key={`${e.name}-${e.role}`}>{e.name}{e.role ? `, ${e.role}` : ''}: {e.state === 'approved' ? `${gettext('approved')} ${e.at || ''}` : e.state === 'changes' ? `${gettext('asked for changes')}${e.note ? `: ${e.note}` : ''}` : gettext('waiting')}</li>))}
          </ol>)}
        {waiting ? (
          <Stack sx={{gap: 1}}>
            <TextField label={gettext('Note (needed to ask for changes)')} value={note} onChange={(event) => setNote(event.target.value)} />
            <Box sx={{display: 'flex', gap: 1}}>
              <Button intent="primary" disabled={busy} onClick={() => run(() => client.sign(report.id, report.revision, 'approve', note))}>{gettext('Approve')}</Button>
              <Button disabled={busy || !note.trim()} onClick={() => run(() => client.sign(report.id, report.revision, 'changes', note))}>{gettext('Ask for changes')}</Button>
            </Box>
          </Stack>) : null}
        {report.status === 'WIP' || report.status === 'DRAFT' ? (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={gettext('Add an approver')} value={name} onChange={(event) => setName(event.target.value)} />
            <TextField label={gettext('Role')} value={role} onChange={(event) => setRole(event.target.value)} />
            <Button disabled={busy || !name.trim()} onClick={async () => { if (await run(() => client.addApprover(report.id, report.revision, name.trim(), role.trim()))) { setName(''); setRole(''); } }}>{gettext('Add approver')}</Button>
          </Box>) : null}
      </Stack>
    </Box>
  );
}

SignOffPanel.propTypes = {client: PropTypes.object.isRequired, report: PropTypes.object.isRequired, busy: PropTypes.bool, run: PropTypes.func.isRequired};
