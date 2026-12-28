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
import {Select} from '../../primitives/Choice';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const reason = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

export default function SourceControlPanel({client, connections = []}) {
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
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.repositories().then((r) => { if (live) { setRepos(r); if (!repo && r.repositories.length) setRepo(r.repositories[0]); } }).catch((e) => { if (live) setProblem(reason(e)); });
    return () => { live = false; };
  }, [client, tick]);
  useEffect(() => {
    let live = true;
    if (!repo) { setState(null); setHistory([]); return undefined; }
    Promise.all([client.status(repo), client.history(repo)]).then(([s, h]) => { if (live) { setState(s); setHistory(h.items); } }).catch((e) => { if (live) setProblem(reason(e)); });
    return () => { live = false; };
  }, [client, repo, tick]);
  useEffect(() => { setDiff(null); setExported(null); setFound(null); }, [repo]);
  if (!repos) return <Box sx={{padding: 2}}>{problem ? <div role="alert">{problem}</div> : gettext('Reading…')}</Box>;
  const run = async (work) => { setProblem(null); try { await work(); reload(); } catch (e) { setProblem(reason(e)); } };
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
              {found.not_written_total ? <div>{found.not_written_total} {gettext('objects could not be compared: Robin has no definition for them.')}</div> : null}
              {found.difference ? <pre style={{maxHeight: 300, overflow: 'auto'}}>{found.difference}</pre> : null}
            </section>) : null}
          {state.tags && state.tags.length ? <div>{gettext('Tags')}: {state.tags.join(', ')}</div> : null}
          {diff ? (
            <section aria-label={gettext('Changes')}>
              <ul>{diff.files.map((f) => <li key={f.path}>{`${f.state}: ${f.path}`}</li>)}</ul>
              {diff.files.length === 0 ? <div>{gettext('Nothing differs.')}</div> : <pre style={{maxHeight: 300, overflow: 'auto'}}>{diff.text}{diff.truncated ? `\n${gettext('(shortened)')}` : ''}</pre>}
            </section>) : null}
          <section aria-label={gettext('History')}>
            <h4 style={{margin: '4px 0'}}>{gettext('History')}</h4>
            {history.length === 0 ? <div>{gettext('No commit yet.')}</div> : (
              <ul style={{listStyle: 'none', paddingLeft: 0}}>{history.map((h) => (
                <li key={h.commit}>{h.commit.slice(0, 8)} {h.subject} <em>{h.author}, {h.at}</em>{h.refs ? ` (${h.refs})` : ''}{' '}
                  <Button aria-label={`${gettext('Compare with the current files')} ${h.commit.slice(0, 8)}`} onClick={() => run(async () => setDiff(await client.diff(repo, h.commit)))}>{gettext('Compare with now')}</Button></li>))}</ul>)}
          </section>
        </>) : null}
    </Box>
  );
}
SourceControlPanel.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};
