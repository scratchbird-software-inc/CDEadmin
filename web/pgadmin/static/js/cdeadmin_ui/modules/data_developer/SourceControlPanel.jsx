/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Source control (docs/DATA_DEVELOPER.md DD-GIT-01, 06): write a connected database's structure into a repository as one SQL file per object, commit it, branch, switch, tag
// and read the history and the differences. Everything is local; push and pull (DD-GIT-07) are not here. Every decision and every refusal is the host's.

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import SeedDataBlock from './SeedDataBlock';
import {MoveDataClient} from './moveDataClient';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

export default function SourceControlPanel({client, connections = [], moveClient}) {
  const mover = useMemo(() => moveClient || new MoveDataClient(), [moveClient]);
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [repos, setRepos] = useState(null);
  const [repo, setRepo] = useState('');
  const [name, setName] = useState('');
  const [state, setState] = useState(null);
  const [message, setMessage] = useState('');
  const [problem, setProblem] = useState(null);
  const [connection, setConnection] = useState('');
  const [exported, setExported] = useState(null);
  const [history, setHistory] = useState([]);
  const [diff, setDiff] = useState(null);
  const [branchName, setBranchName] = useState('');
  const [tagName, setTagName] = useState('');
  const [found, setFound] = useState(null);
  const [remoteUrl, setRemoteUrl] = useState('');
  const [notice, setNotice] = useState(null);
  const [editing, setEditing] = useState(null);
  const [editText, setEditText] = useState('');
  const [pulled, setPulled] = useState(null);
  const [migName, setMigName] = useState('');
  const [made, setMade] = useState(null);
  const [left, setLeft] = useState('');
  const [right, setRight] = useState('working');
  const [between, setBetween] = useState(null);
  const [betweenDiff, setBetweenDiff] = useState(null);
  const [pairs, setPairs] = useState([]);
  const [betweenPlan, setBetweenPlan] = useState(null);
  const [betweenName, setBetweenName] = useState('');
  const [renames, setRenames] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [typed, setTyped] = useState('');
  const [reason, setReason] = useState('');
  const [withDrops, setWithDrops] = useState(false);
  const [ticked, setTicked] = useState([]);
  const [receipt, setReceipt] = useState(null);
  const [record, setRecord] = useState(null);
  const [structureDrift, setStructureDrift] = useState(null);
  const [ranMigration, setRanMigration] = useState(null);
  const [migTyped, setMigTyped] = useState('');
  const [migTicked, setMigTicked] = useState([]);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.repositories().then((r) => { if (live) { setRepos(r); if (!repo && r.repositories.length) setRepo(r.repositories[0]); } }).catch((e) => { if (live) setProblem(why(e)); });
    return () => { live = false; };
  }, [client, tick]);
  useEffect(() => {
    let live = true;
    if (!repo) { setState(null); setHistory([]); return undefined; }
    Promise.all([client.status(repo), client.history(repo)]).then(([s, h]) => { if (live) { setState(s); setHistory(h.items); } }).catch((e) => { if (live) setProblem(why(e)); });
    return () => { live = false; };
  }, [client, repo, tick]);
  useEffect(() => { setDiff(null); setStructureDrift(null); setExported(null); setFound(null); setPulled(null); setNotice(null); setRemoteUrl(''); setMade(null); setBetween(null); setBetweenPlan(null); setBetweenDiff(null); setPairs([]); setRenames([]); setCandidates([]); setReceipt(null); setRecord(null); setRanMigration(null); setMigTicked([]); setTicked([]); setTyped(''); }, [repo]);
  if (!repos) return <Box sx={{padding: 2}}>{problem ? <div role="alert">{problem}</div> : gettext('Reading…')}</Box>;
  const run = async (work) => { setProblem(null); try { await work(); reload(); } catch (e) { setProblem(why(e)); } };
  const chosen = usable.find((c) => String(c.id) === connection);
  const sideOf = (c) => ({sid: c.serverId, database_target_id: c.databaseTargetId || null});
  const write = repos.can_write;
  return (
    <Box data-testid="source-control" sx={{padding: 2, display: 'flex', flexDirection: 'column', gap: 1.5}}>
      <p style={{margin: 0}}>{gettext('The structure of a database as files: one SQL file per object, in the database\'s own SQL, in folders by schema and kind. Everything here is local; nothing is pushed.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Repository')} value={repo} options={[{value: '', label: repos.repositories.length ? gettext('Choose a repository') : gettext('None yet')}, ...repos.repositories.map((r) => ({value: r, label: r}))]} onChange={(v) => setRepo(v)} />
        {write ? <><TextField label={gettext('New repository')} value={name} onChange={(e) => setName(e.target.value)} />
          <Button disabled={!name.trim()} onClick={() => run(async () => { const made = await client.create(name.trim()); setRepo(made.repository); setName(''); })}>{gettext('Create repository')}</Button></> : <span>{gettext('Changing needs the permission to export and commit structure files.')}</span>}
      </Box>
      {repo && state ? (
        <>
          <div role="status">{gettext('Branch')}: <strong>{state.branch || gettext('none yet')}</strong>{state.head ? ` (${state.head.slice(0, 8)})` : ''}; {state.changes_total === 0 ? gettext('no uncommitted changes') : `${state.changes_total} ${gettext('uncommitted changes')}`}</div>
          {write ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <Select label={gettext('Database')} value={connection} options={[{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]} onChange={(v) => setConnection(v)} />
              <Button disabled={!chosen} onClick={() => run(async () => setExported(await client.exportStructure(repo, sideOf(chosen), chosen.label || chosen.name, false, '')))}>{gettext('Write structure files')}</Button>
              <Button intent="primary" disabled={!chosen} onClick={() => run(async () => setExported(await client.exportStructure(repo, sideOf(chosen), chosen.label || chosen.name, true, message.trim() || undefined)))}>{gettext('Write and commit')}</Button>
            </Box>) : null}
          {exported ? (
            <div role="status">{exported.files} {gettext('files written')}; {exported.not_written_total} {gettext('objects could not be written')}.
              {exported.not_written_total ? <ul>{exported.not_written.slice(0, 20).map((s) => <li key={`${s.kind}:${s.name}`}>{`${s.kind} ${s.name}: ${s.reason}`}</li>)}</ul> : null}
              {exported.warnings.map((w) => <div key={w}>{w}</div>)}</div>) : null}
          {write ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Message')} value={message} onChange={(e) => setMessage(e.target.value)} />
              <Button disabled={!message.trim() || state.changes_total === 0} onClick={() => run(async () => { await client.commit(repo, message.trim()); setMessage(''); })}>{gettext('Commit')}</Button>
              <Button onClick={() => run(async () => setDiff(await client.diff(repo)))}>{gettext('Show changes')}</Button>
            </Box>) : <Button onClick={() => run(async () => setDiff(await client.diff(repo)))}>{gettext('Show changes')}</Button>}
          {write ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <Select label={gettext('Switch to branch')} value="" options={[{value: '', label: gettext('Choose a branch')}, ...(state.branches || []).filter((b) => b !== state.branch).map((b) => ({value: b, label: b}))]}
                onChange={(v) => { if (v) run(() => client.switchBranch(repo, v)); }} />
              <TextField label={gettext('New branch')} value={branchName} onChange={(e) => setBranchName(e.target.value)} />
              <Button disabled={!branchName.trim()} onClick={() => run(async () => { await client.createBranch(repo, branchName.trim()); setBranchName(''); })}>{gettext('Create branch')}</Button>
              <TextField label={gettext('Tag the last commit')} value={tagName} onChange={(e) => setTagName(e.target.value)} />
              <Button disabled={!tagName.trim()} onClick={() => run(async () => { await client.tag(repo, tagName.trim()); setTagName(''); })}>{gettext('Tag')}</Button>
            </Box>) : null}
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <Button disabled={!chosen} onClick={() => run(async () => setFound(await client.compare(repo, sideOf(chosen))))}>{gettext('Compare the files with this database')}</Button>
          </Box>
          {found ? (
            <section aria-label={gettext('Files against the database')}>
              <div role="status">{found.drifted ? gettext('The database differs from the files.') : gettext('The database matches the files.')} {found.same} {gettext('objects are the same')}.</div>
              {found.changed.length ? <><h4 style={{margin: '4px 0'}}>{gettext('Changed')}</h4><ul style={{listStyle: 'none', paddingLeft: 0}}>{found.changed.map((c) => (
                <li key={c.path}>{`${c.kind} ${c.name}`}{c.formatting_only ? ` (${gettext('formatting only')})` : ''}{' '}
                  <Button aria-label={`${gettext('Show the difference of')} ${c.name}`} onClick={() => run(async () => setFound({...found, difference: (await client.compare(repo, sideOf(chosen), null, c.path)).difference}))}>{gettext('Show difference')}</Button></li>))}</ul></> : null}
              {found.only_in_files.length ? <><h4 style={{margin: '4px 0'}}>{gettext('In the files, not in the database')}</h4><ul>{found.only_in_files.map((o) => <li key={o.path}>{o.path}</li>)}</ul></> : null}
              {found.only_in_database.length ? <><h4 style={{margin: '4px 0'}}>{gettext('In the database, not in the files')}</h4><ul>{found.only_in_database.map((o) => <li key={o.path}>{`${o.kind} ${o.name}`}</li>)}</ul></> : null}
              {found.not_written_total ? <div>{found.not_written_total} {gettext('objects could not be compared: Studio has no definition for them.')}</div> : null}
              {found.difference ? <pre style={{maxHeight: 300, overflow: 'auto'}}>{found.difference}</pre> : null}
            </section>) : null}
          {state.merging || pulled?.state === 'conflict' ? (
            <section aria-label={gettext('Conflicts')}>
              <div role="alert">{gettext('The remote and this repository both changed these files. Nothing is committed until every one is settled.')}</div>
              {(state.conflicts?.length ? state.conflicts : pulled?.conflicts || []).map((c) => (
                <div key={c.path} style={{borderTop: '1px solid', paddingTop: 4}}>
                  <strong>{c.path}</strong>
                  {c.in_structure ? (
                    <>
                      <Box sx={{display: 'flex', gap: 1}}>
                        <pre aria-label={`${gettext('Mine')} ${c.path}`} style={{flex: 1, maxHeight: 200, overflow: 'auto'}}>{c.mine === null ? gettext('(removed here)') : c.mine}</pre>
                        <pre aria-label={`${gettext('Theirs')} ${c.path}`} style={{flex: 1, maxHeight: 200, overflow: 'auto'}}>{c.theirs === null ? gettext('(removed there)') : c.theirs}</pre>
                      </Box>
                      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                        <Button aria-label={`${gettext('Keep mine')} ${c.path}`} onClick={() => run(() => client.resolve(repo, c.path, 'mine'))}>{gettext('Keep mine')}</Button>
                        <Button aria-label={`${gettext('Take theirs')} ${c.path}`} onClick={() => run(() => client.resolve(repo, c.path, 'theirs'))}>{gettext('Take theirs')}</Button>
                        <Button aria-label={`${gettext('Edit')} ${c.path}`} onClick={() => { setEditing(c.path); setEditText(c.mine || c.theirs || ''); }}>{gettext('Edit')}</Button>
                      </Box>
                      {editing === c.path ? (
                        <Box sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
                          <textarea aria-label={gettext('Edited text')} rows={8} value={editText} onChange={(e) => setEditText(e.target.value)} />
                          <Button intent="primary" onClick={() => run(async () => { await client.resolve(repo, c.path, 'edit', editText); setEditing(null); })}>{gettext('Use this text')}</Button>
                        </Box>) : null}
                    </>) : <div>{gettext('This file is outside the structure folder; settle it with Git itself.')}</div>}
                </div>))}
              <Box sx={{display: 'flex', gap: 1, paddingTop: 1}}>
                <Button intent="primary" onClick={() => run(async () => { await client.finishMerge(repo); setPulled(null); setNotice(gettext('The merge was committed.')); })}>{gettext('Finish the merge')}</Button>
                <Button onClick={() => run(async () => { await client.abortMerge(repo); setPulled(null); setNotice(gettext('The merge was cancelled; the repository is as it was.')); })}>{gettext('Cancel the merge')}</Button>
              </Box>
            </section>) : null}
          {notice ? <div role="status">{notice}</div> : null}
          {write || state.can_remote ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Remote address (https or a folder)')} value={remoteUrl || state.remote?.url || ''} onChange={(e) => setRemoteUrl(e.target.value)} />
              {state.can_remote ? <>
                <Button disabled={!remoteUrl.trim()} onClick={() => run(async () => { await client.setRemote(repo, remoteUrl.trim()); setRemoteUrl(''); })}>{gettext('Save remote')}</Button>
                <Button disabled={!state.remote || state.merging} onClick={() => run(async () => { const r = await client.pull(repo); setPulled(r); setNotice(r.state === 'conflict' ? null : `${gettext('Pull')}: ${r.state}`); })}>{gettext('Pull')}</Button>
                <Button disabled={!state.remote || state.merging} onClick={() => run(async () => { const r = await client.push(repo); setNotice(`${gettext('Push')}: ${r.state}`); })}>{gettext('Push')}</Button></> : <span>{gettext('Push and pull need the permission to use a remote.')}</span>}
            </Box>) : null}
          <section aria-label={gettext('Migration')}>
            <h4 style={{margin: '4px 0'}}>{gettext('Migration')}</h4>
            <p style={{margin: 0}}>{gettext('A numbered script that would bring the connected database to the files. Studio writes it for you to read and run; it never runs it. A changed definition is shown as a comment for you to decide.')}</p>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Migration name')} value={migName} onChange={(e) => setMigName(e.target.value)} />
              <Button disabled={!chosen} onClick={() => run(async () => { const got = await client.migration(repo, sideOf(chosen), migName.trim() || 'preview', false, false, renames); setMade(got); if (!renames.length) setCandidates(got.proposals || []); })}>{gettext('Preview the migration')}</Button>
              {write ? <Button intent="primary" disabled={!chosen || !migName.trim()} onClick={() => run(async () => setMade(await client.migration(repo, sideOf(chosen), migName.trim(), true, true, renames)))}>{gettext('Write and commit the migration')}</Button> : null}
            </Box>
            {made ? (
              <div role="status">{made.path ? `${gettext('Written')}: ${made.path}. ` : ''}{made.renames ? `${made.renames} ${gettext('to rename')}, ` : ''}{made.creates} {gettext('to create')}, {made.review} {gettext('to review')}, {made.drops} {gettext('to drop')} ({made.destructive} {gettext('destructive')}).
                {made.steps.length === 0 ? <div>{gettext('The database already matches the files.')}</div> : <pre aria-label={gettext('Script')} style={{maxHeight: 300, overflow: 'auto'}}>{made.script}</pre>}</div>) : null}
            {made && candidates.length ? (
              <div aria-label={gettext('Mapping review')} role="group">
                <strong>{gettext('Possible renames')}</strong>
                <p style={{margin: 0}}>{gettext('These pairs of an object the database has and a file it lacks look like one object under two names. Nothing is treated as a rename until you confirm it; a pair you leave alone stays a drop and a create.')}</p>
                {candidates.map((c) => {
                  const on = renames.some((r) => r.from === c.from);
                  return (
                    <div key={c.from}>
                      <Checkbox label={`${c.kind} ${c.from_name} → ${c.to_name}. ${c.basis}${c.can_rename ? '' : ` ${c.note}`}`} checked={on} disabled={!c.can_rename}
                        onChange={(v) => run(async () => { const next = v ? [...renames, {from: c.from, to: c.to}] : renames.filter((r) => r.from !== c.from); setRenames(next); setMade(await client.migration(repo, sideOf(chosen), migName.trim() || 'preview', false, false, next)); })} />
                    </div>);
                })}
              </div>) : null}
            {made && made.steps.length ? (
              <div aria-label={gettext('Deploy')} role="group" style={{borderTop: '1px solid', paddingTop: 6}}>
                <h4 style={{margin: '4px 0'}}>{gettext('Deploy')}</h4>
                <p style={{margin: 0}}>{gettext('Run what Studio can write against the connected database. First it records that no maintenance window was checked, keeps the structure of what it will touch, and checks that the database is still as previewed. Every database is treated as production: type its name, and tick each destructive step. If a step cannot be confirmed its outcome is shown as unknown and is never retried.')}</p>
                {made.review ? <div role="alert">{made.review} {gettext('step(s) need a decision from you and cannot be run by Studio. Settle them first.')}</div> : null}
                <Checkbox label={gettext('Also run the drops')} checked={withDrops} onChange={(c) => setWithDrops(Boolean(c))} />
                {withDrops ? made.steps.filter((x) => x.action === 'drop' && x.destructive).map((x) => (
                  <Checkbox key={x.path} label={`${gettext('I accept that this removes')} ${x.kind} ${x.name} ${gettext('and the data it holds')}`} checked={ticked.includes(x.path)}
                    onChange={(c) => setTicked(c ? [...ticked, x.path] : ticked.filter((p) => p !== x.path))} />)) : null}
                <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                  <TextField label={gettext('Reason for the time (optional)')} value={reason} onChange={(e) => setReason(e.target.value)} />
                  <TextField label={gettext('Type the name of the database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} />
                  <Button intent="danger" disabled={!chosen || !typed || made.review > 0 || !state.deploy_allowed}
                    onClick={() => run(async () => setReceipt((await client.deploy(repo, {side: sideOf(chosen), label: chosen.label || chosen.name, typed, expected_revision: made.revision, renames, include_drops: withDrops, acknowledged: ticked, reason})).receipt))}>{gettext('Deploy')}</Button>
                </Box>
                {!state.deploy_allowed ? <div>{gettext('Deploying needs the permission to deploy to production.')}</div> : null}
              </div>) : null}
            {receipt ? (
              <section aria-label={gettext('Receipt')} role="status">
                <strong>{{ok: gettext('Deployed'), failed: gettext('Failed'), unknown: gettext('Outcome unknown')}[receipt.outcome]}</strong>: {receipt.note}
                <ul>{receipt.steps.map((x) => <li key={x.path}>{`${x.n}. ${x.action} ${x.kind} ${x.name}: ${x.state}${x.error ? ` (${x.error})` : ''}`}</li>)}</ul>
                <ul>{receipt.safeguards.map((g) => <li key={g.step}>{`${g.step}. ${g.name}: ${g.state}. ${g.detail}`}</li>)}</ul>
              </section>) : null}
            {state.migrations && state.migrations.length ? <div>{gettext('Migrations in this repository')}: {state.migrations.join(', ')}</div> : null}
            {state.migrations && state.migrations.length ? (
              <div aria-label={gettext('Migration record')} role="group" style={{borderTop: '1px solid', paddingTop: 6}}>
                <h4 style={{margin: '4px 0'}}>{gettext('Run migrations and the record')}</h4>
                <p style={{margin: 0}}>{gettext('The target database keeps a small table listing the scripts that have run, and Studio keeps its own copy so a difference can be shown. The first run adds that table to the database. A script that has run is never run again, even if it was edited. Scripts with a step that still needs your decision cannot be run.')}</p>
                <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
                  <Button disabled={!chosen} onClick={() => run(async () => setRecord(await client.migrationStatus(repo, sideOf(chosen))))}>{gettext('Check the database against the scripts')}</Button>
                  <Button disabled={!chosen} onClick={() => run(async () => setStructureDrift(await client.migrationDrift(repo, sideOf(chosen))))}>{gettext('Check the structure against the recorded migrations')}</Button>
                  {record && record.drift.length ? <Button disabled={!chosen} onClick={() => run(async () => setRecord(await client.migrationStatus(repo, sideOf(chosen), true)))}>{gettext('Make Studio\'s record match the database')}</Button> : null}
                </Box>
                {record ? (
                  <div>
                    {record.notes.map((n) => <div key={n}>{n}</div>)}
                    <ul>{record.items.map((i) => <li key={i.number}>{`${String(i.number).padStart(4, '0')} ${i.name || ''}: ${{pending: gettext('pending'), applied: gettext('applied'), changed: gettext('changed since it was applied'), missing: gettext('recorded as applied, but the script is missing'), out_of_order: gettext('pending, but a later script has already run'), unknown: gettext('outcome unknown')}[i.state]}`}</li>)}</ul>
                    {record.drift.length ? <div role="alert"><strong>{gettext('The database and Studio disagree')}</strong><ul>{record.drift.map((d) => <li key={d.number}>{`${String(d.number).padStart(4, '0')}: ${d.what}`}</li>)}</ul></div> : null}
                    {record.items.filter((i) => i.state === 'pending' || i.state === 'out_of_order').slice(0, 1).map((i) => (
                      <div key={i.number}>
                        {i.review ? <div role="alert">{`${i.review} ${gettext('step(s) of this script still need a decision from you.')}`}</div> : null}
                        {i.destructive.map((d) => <Checkbox key={d.n} label={`${gettext('I accept that step')} ${d.n} ${gettext('removes')} ${d.kind} ${d.name} ${gettext('and the data it holds')}`} checked={migTicked.includes(d.n)} onChange={(c) => setMigTicked(c ? [...migTicked, d.n] : migTicked.filter((n) => n !== d.n))} />)}
                        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                          <TextField label={gettext('Type the name of the database to confirm the run')} value={migTyped} onChange={(e) => setMigTyped(e.target.value)} />
                          <Button intent="danger" disabled={!chosen || !migTyped || i.review > 0 || !state.deploy_allowed}
                            onClick={() => run(async () => { setRanMigration(await client.migrationApply(repo, {side: sideOf(chosen), label: chosen.label || chosen.name, typed: migTyped, number: i.number, acknowledged: migTicked})); setRecord(await client.migrationStatus(repo, sideOf(chosen))); })}>{`${gettext('Run script')} ${String(i.number).padStart(4, '0')}`}</Button>
                        </Box>
                      </div>))}
                  </div>) : null}
                {structureDrift ? (
                  <section aria-label={gettext('Structure against the recorded migrations')} role="status">
                    <strong>{structureDrift.drifted ? gettext('The structure has drifted from what the recorded migrations left') : gettext('The structure matches what the recorded migrations left')}</strong>
                    <div>{`${gettext('Compared with the structure files as they were when script')} ${structureDrift.basis.file} ${gettext('was committed')}.`}</div>
                    {structureDrift.changed.length ? <ul aria-label={gettext('Changed in the database')}>{structureDrift.changed.map((c) => <li key={c.path}>{`${gettext('Changed')}: ${c.kind} ${c.name}${c.formatting_only ? ` (${gettext('formatting only')})` : ''}`}</li>)}</ul> : null}
                    {structureDrift.only_in_database.length ? <ul aria-label={gettext('Only in the database')}>{structureDrift.only_in_database.map((o) => <li key={o.path}>{`${gettext('Not from any migration')}: ${o.kind} ${o.name}`}</li>)}</ul> : null}
                    {structureDrift.only_in_files.length ? <ul aria-label={gettext('Missing from the database')}>{structureDrift.only_in_files.map((o) => <li key={o.path}>{`${gettext('Missing')}: ${o.path}`}</li>)}</ul> : null}
                    {structureDrift.changed_since.length ? <div>{`${gettext('Scripts changed, missing or unsettled')}: ${structureDrift.changed_since.join(', ')}.`}</div> : null}
                    {structureDrift.unmigrated && (structureDrift.unmigrated.added || structureDrift.unmigrated.removed || structureDrift.unmigrated.changed) ? <div>{`${gettext('The files have moved on with no script')}: ${structureDrift.unmigrated.added} ${gettext('added')}, ${structureDrift.unmigrated.removed} ${gettext('removed')}, ${structureDrift.unmigrated.changed} ${gettext('changed')}.`}</div> : null}
                  </section>) : null}
                {ranMigration ? (
                  <section aria-label={gettext('Migration result')} role="status">
                    <strong>{{ok: ranMigration.recorded ? gettext('Applied and recorded') : gettext('Steps ran, not recorded'), failed: gettext('Failed'), unknown: gettext('Outcome unknown')}[ranMigration.outcome]}</strong>: {ranMigration.note}
                    <ul>{ranMigration.steps.map((x) => <li key={x.n}>{`${x.n}. ${x.action} ${x.kind} ${x.name}: ${x.state}${x.error ? ` (${x.error})` : ''}`}</li>)}</ul>
                  </section>) : null}
              </div>) : null}
          </section>
          {state.tags && state.tags.length ? <div>{gettext('Tags')}: {state.tags.join(', ')}</div> : null}
          {diff ? (
            <section aria-label={gettext('Changes')}>
              <ul>{diff.files.map((f) => <li key={f.path}>{`${f.state}: ${f.path}`}</li>)}</ul>
              {diff.files.length === 0 ? <div>{gettext('Nothing differs.')}</div> : <pre style={{maxHeight: 300, overflow: 'auto'}}>{diff.text}{diff.truncated ? `\n${gettext('(shortened)')}` : ''}</pre>}
            </section>) : null}
          <SeedDataBlock client={client} repository={repo} connections={usable} canWrite={Boolean(write)} canApply={Boolean(state?.seed_apply_allowed)} tables={(side) => mover.tables(side)} />
          <section aria-label={gettext('History')}>
            <h4 style={{margin: '4px 0'}}>{gettext('History')}</h4>
            <div aria-label={gettext('Compare two states')} role="group" style={{borderTop: '1px solid', paddingTop: 6}}>
              <h4 style={{margin: '4px 0'}}>{gettext('Compare two states of the files')}</h4>
              <p style={{margin: 0}}>{gettext('Compare the structure files as they are in two places: the working copy, a branch, a tag or a commit. Nothing is read from a database. The plan says what it would take to turn the first state into the second, with renames only as you confirm them.')}</p>
              <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                {[[gettext('From state'), left, setLeft], [gettext('To state'), right, setRight]].map(([label, value, set]) => (
                  <Select key={label} label={label} value={value} onChange={(v) => { set(v); setBetween(null); setBetweenPlan(null); setPairs([]); }}
                    options={[{value: '', label: gettext('Choose a state')}, {value: 'working', label: gettext('Working copy')}, ...(state.branches || []).map((b) => ({value: b, label: `${gettext('Branch')} ${b}`})), ...(state.tags || []).map((t) => ({value: t, label: `${gettext('Tag')} ${t}`})), ...history.map((h) => ({value: h.commit, label: `${h.commit.slice(0, 8)} ${h.subject}`}))]} />))}
                <Button disabled={!left || !right} onClick={() => run(async () => { setBetweenPlan(null); setPairs([]); setBetween(await client.compareFiles(repo, left, right)); })}>{gettext('Compare the two states')}</Button>
              </Box>
              {between ? (
                <div role="status">
                  <div>{`${between.added_total} ${gettext('added')}, ${between.removed_total} ${gettext('removed')}, ${between.changed_total} ${gettext('changed')}, ${between.same} ${gettext('unchanged')}.`}</div>
                  <ul>
                    {between.added.map((a) => <li key={a.path}>{`${gettext('Added')}: ${a.path}`}</li>)}
                    {between.removed.map((r) => <li key={r.path}>{`${gettext('Removed')}: ${r.path}`}</li>)}
                    {between.changed.map((c) => (
                      <li key={c.path}>{`${gettext('Changed')}: ${c.path}${c.formatting_only ? ` (${gettext('formatting only')})` : ''} `}
                        <Button aria-label={`${gettext('Show the difference of')} ${c.path}`} onClick={() => run(async () => setBetweenDiff((await client.compareFiles(repo, left, right, c.path)).difference))}>{gettext('Show the difference')}</Button></li>))}
                  </ul>
                  {betweenDiff ? <pre aria-label={gettext('Difference')} style={{maxHeight: 240, overflow: 'auto'}}>{betweenDiff}</pre> : null}
                  {between.proposals.map((p) => {
                    const on = pairs.some((x) => x.from === p.from);
                    return (
                      <Checkbox key={p.from} label={`${gettext('Treat as renamed')}: ${p.kind} ${p.from_name} → ${p.to_name}. ${p.basis}${p.can_rename ? '' : ` ${p.note}`}`} checked={on} disabled={!p.can_rename}
                        onChange={(v) => setPairs(v ? [...pairs, {from: p.from, to: p.to}] : pairs.filter((x) => x.from !== p.from))} />);
                  })}
                  <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                    <Button onClick={() => run(async () => setBetweenPlan(await client.planFiles(repo, {left, right, renames: pairs, name: betweenName.trim() || 'preview'})))}>{gettext('Preview the plan between them')}</Button>
                    {write ? <TextField label={gettext('Name of the migration')} value={betweenName} onChange={(e) => setBetweenName(e.target.value)} /> : null}
                    {write ? <Button intent="primary" disabled={!betweenName.trim()} onClick={() => run(async () => setBetweenPlan(await client.planFiles(repo, {left, right, renames: pairs, name: betweenName.trim(), write: true, commit: true})))}>{gettext('Write and commit the plan as a migration')}</Button> : null}
                  </Box>
                </div>) : null}
              {betweenPlan ? (
                <div aria-label={gettext('Plan between the states')} role="status">{betweenPlan.path ? `${gettext('Written')}: ${betweenPlan.path}. ` : ''}{`${betweenPlan.renames} ${gettext('to rename')}, ${betweenPlan.creates} ${gettext('to create')}, ${betweenPlan.review} ${gettext('to review')}, ${betweenPlan.drops} ${gettext('to drop')} (${betweenPlan.destructive} ${gettext('destructive')}).`}
                  {betweenPlan.steps.length === 0 ? <div>{gettext('The two states have the same structure.')}</div> : betweenPlan.script ? <pre aria-label={gettext('Plan script')} style={{maxHeight: 300, overflow: 'auto'}}>{betweenPlan.script}</pre> : null}</div>) : null}
            </div>
            {history.length === 0 ? <div>{gettext('No commit yet.')}</div> : (
              <ul style={{listStyle: 'none', paddingLeft: 0}}>{history.map((h) => (
                <li key={h.commit}>{h.commit.slice(0, 8)} {h.subject} <em>{h.author}, {h.at}</em>{h.refs ? ` (${h.refs})` : ''}{' '}
                  <Button aria-label={`${gettext('Compare with the current files')} ${h.commit.slice(0, 8)}`} onClick={() => run(async () => setDiff(await client.diff(repo, h.commit)))}>{gettext('Compare with now')}</Button></li>))}</ul>)}
          </section>
        </>) : null}
    </Box>
  );
}
SourceControlPanel.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array, moveClient: PropTypes.object};
