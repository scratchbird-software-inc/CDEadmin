/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The asset registry grid (docs/PROJECT_MANAGER.md PM-AST-03; docs/UI_PROJECT_MANAGER_SCREENS.md, Assets). It replaces the
// spreadsheet: a type chip per asset type, search, a status filter, sort, group, a frozen name column, editing in the cell, paste
// down a column, fill down, a bulk change that is previewed before it is applied, and saved views. Every rule is the server's
// (work_store/assets.py): an asset that moved since it was read is refused, a bulk change is all or nothing, and this screen
// only shows the answer. Saved views are a per-viewer convenience kept in the browser.

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const STATES = [['', 'Any status'], ['ok', 'Ok'], ['due_soon', 'Due soon'], ['expired', 'Expired'], ['not_tracked', 'Not tracked']];
const STATE_TEXT = {ok: 'Ok', due_soon: 'Due soon', expired: 'Expired', not_tracked: 'Not tracked'};
const PAGE = 100;
const VIEWS_KEY = 'cdeadmin.assets.views';

function readViews() {
  try { return JSON.parse(window.localStorage.getItem(VIEWS_KEY) || '{}') || {}; } catch (e) { return {}; }
}
function writeViews(views) {
  try { window.localStorage.setItem(VIEWS_KEY, JSON.stringify(views)); } catch (e) { /* a view is a convenience */ }
}

// The text of a cell as a person reads and edits it; unknown is shown as unknown, never blank.
const cellText = (value) => (value === undefined || value === null ? '' : String(value));

export default function AssetGrid({client, typeId: chosenType, onTypeChange, onChanged, onOpenDetails, onTypesLoaded}) {
  const [types, setTypes] = useState([]);
  const [ownType, setOwnType] = useState(null);             // used when the caller does not hold the chosen type
  const typeId = chosenType === undefined ? ownType : chosenType;
  const setTypeId = onTypeChange || setOwnType;
  const [page, setPage] = useState({total: 0, assets: []});
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [sort, setSort] = useState('name');
  const [descending, setDescending] = useState(false);
  const [groupBy, setGroupBy] = useState('');
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState([]);
  const [editing, setEditing] = useState(null);           // {id, key, text}
  const [message, setMessage] = useState(null);           // {kind: 'error'|'info', text}
  const [bulk, setBulk] = useState(null);                 // {key, text, preview}
  const [views, setViews] = useState(readViews);
  const [viewName, setViewName] = useState('');
  const [newName, setNewName] = useState('');
  const [reload, setReload] = useState(0);
  const lastClicked = useRef(null);

  const type = useMemo(() => types.find((item) => item.id === typeId) || null, [types, typeId]);
  const fields = useMemo(() => type?.fields || [], [type]);
  const fail = (error) => setMessage({kind: 'error', text: workErrorMessage(error)});

  useEffect(() => {
    let live = true;
    client.types().then((list) => {
      if (!live) return;
      setTypes(list);
      onTypesLoaded?.(list);
      if (!typeId || !list.some((item) => item.id === typeId)) setTypeId(list[0]?.id || null);
    }).catch(fail);
    return () => { live = false; };
  }, [client, reload]);

  useEffect(() => {
    if (!typeId) return undefined;
    let live = true;
    client.assets(typeId, {query, status, sort, descending, limit: PAGE, offset}).then((answer) => {
      if (live) setPage(answer);
    }).catch(fail);
    return () => { live = false; };
  }, [client, typeId, query, status, sort, descending, offset, reload]);

  const refresh = useCallback(() => { setReload((n) => n + 1); onChanged?.(); }, [onChanged]);
  const chooseType = (id) => {
    setTypeId(id); setOffset(0); setSelected([]); setEditing(null); setBulk(null); setMessage(null);
    setSort('name'); setDescending(false); setGroupBy('');
  };
  const sortBy = (key) => {
    if (sort === key) setDescending(!descending); else { setSort(key); setDescending(false); }
    setOffset(0);
  };

  const rows = page.assets || [];
  const grouped = useMemo(() => {
    if (!groupBy) return [{label: null, rows}];
    const groups = new Map();
    rows.forEach((row) => {
      const label = groupBy === 'status' ? (STATE_TEXT[row.status?.state] || 'Not tracked')
        : (cellText(row.values?.[groupBy]) || 'Unknown');
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(row);
    });
    return [...groups.entries()].map(([label, items]) => ({label, rows: items}));
  }, [rows, groupBy]);

  const toggle = (row, event) => {
    setSelected((current) => {
      if (event?.shiftKey && lastClicked.current) {
        const ids = rows.map((item) => item.id);
        const [a, b] = [ids.indexOf(lastClicked.current), ids.indexOf(row.id)].sort((x, y) => x - y);
        return [...new Set([...current, ...ids.slice(a, b + 1)])];
      }
      return current.includes(row.id) ? current.filter((id) => id !== row.id) : [...current, row.id];
    });
    lastClicked.current = row.id;
  };

  const startEdit = (row, key) => setEditing({id: row.id, key,
    text: key === 'name' ? row.name : cellText(row.values?.[key])});

  const save = async (row, key, text) => {
    setEditing(null);
    const current = key === 'name' ? row.name : cellText(row.values?.[key]);
    if (text === current) return;
    try {
      await client.update(row.id, key === 'name' ? {name: text, expectedVersion: row.version}
        : {values: {[key]: text === '' ? null : text}, expectedVersion: row.version});
      setMessage(null);
    } catch (error) { fail(error); }
    refresh();
  };

  // Paste a column of lines into the cell and the cells below it: each line is one asset's value, in the order shown.
  const pasteDown = async (event, row, key) => {
    const text = event.clipboardData?.getData('text') || '';
    const lines = text.replace(/\r\n?/g, '\n').replace(/\n$/, '').split('\n');
    if (lines.length < 2) return;                      // a single value is ordinary typing
    event.preventDefault();
    const start = rows.findIndex((item) => item.id === row.id);
    const targets = rows.slice(start, start + lines.length);
    setEditing(null);
    let done = 0;
    try {
      for (let i = 0; i < targets.length; i += 1) {
        const value = lines[i].split('\t')[0];
         
        await client.update(targets[i].id, key === 'name' ? {name: value, expectedVersion: targets[i].version}
          : {values: {[key]: value === '' ? null : value}, expectedVersion: targets[i].version});
        done += 1;
      }
      setMessage({kind: 'info', text: `Pasted ${done} value${done === 1 ? '' : 's'}.`
        + (lines.length > targets.length ? ` ${lines.length - targets.length} more lines than rows were not used.` : '')});
    } catch (error) {
      setMessage({kind: 'error', text: `${workErrorMessage(error)} ${done} of ${targets.length} pasted before it stopped.`});
    }
    refresh();
  };

  const exportXlsx = () => { const link = document.createElement('a'); link.href = client.exportUrl(typeId, 'xlsx'); link.download = ''; link.click(); };
  const exportCsv = () => { const link = document.createElement('a'); link.href = client.exportUrl(typeId); link.download = ''; link.click(); };

  const addAsset = async () => {
    const name = newName.trim();
    if (!name) return;
    try {
      await client.create(typeId, name, {});
      setNewName(''); setMessage(null);
    } catch (error) { fail(error); }
    refresh();
  };

  const removeSelected = async () => {
    const targets = rows.filter((row) => selected.includes(row.id));
    let done = 0;
    try {
      for (let i = 0; i < targets.length; i += 1) {
         
        await client.remove(targets[i].id, targets[i].version);
        done += 1;
      }
      setMessage({kind: 'info', text: `Deleted ${done}. A deleted asset can be restored.`});
    } catch (error) {
      setMessage({kind: 'error', text: `${workErrorMessage(error)} ${done} of ${targets.length} deleted.`});
    }
    setSelected([]);
    refresh();
  };

  // Fill down: the first selected row's value of a column goes to the other selected rows; previewed first, applied all or nothing.
  const startFill = async (key) => {
    const chosen = rows.filter((row) => selected.includes(row.id));
    if (chosen.length < 2) { setMessage({kind: 'error', text: 'Select two or more rows to fill down.'}); return; }
    const text = key === 'name' ? '' : cellText(chosen[0].values?.[key]);
    await previewBulk(key, text, chosen);
  };
  const previewBulk = async (key, text, chosen = rows.filter((row) => selected.includes(row.id))) => {
    try {
      const preview = await client.bulkPreview(typeId, chosen.map((row) => row.id), {[key]: text === '' ? null : text});
      setBulk({key, text, preview, versions: Object.fromEntries(chosen.map((row) => [row.id, row.version]))});
      setMessage(null);
    } catch (error) { fail(error); }
  };
  const applyBulk = async () => {
    try {
      const done = await client.bulkApply(typeId, bulk.preview.assets.map((item) => item.id),
        {[bulk.key]: bulk.text === '' ? null : bulk.text}, bulk.versions);
      setMessage({kind: 'info', text: `Changed ${done.changed}; ${done.unchanged} already had that value.`});
      setBulk(null);
    } catch (error) { fail(error); }
    refresh();
  };

  const saveView = () => {
    const name = viewName.trim();
    if (!name) return;
    const next = {...views, [name]: {typeId, query, status, sort, descending, groupBy}};
    setViews(next); writeViews(next); setViewName('');
  };
  const openView = (name) => {
    const view = views[name];
    if (!view) return;
    setTypeId(view.typeId); setQuery(view.query || ''); setStatus(view.status || ''); setSort(view.sort || 'name');
    setDescending(Boolean(view.descending)); setGroupBy(view.groupBy || ''); setOffset(0); setSelected([]);
  };

  const columns = [{key: 'name', label: 'Name'}, ...fields.map((field) => ({key: field.key, label: field.label, type: field.type})),
    {key: 'status', label: 'Status'}];
  const total = page.total || 0;
  const sortMark = (key) => (sort === key ? (descending ? ' ▼' : ' ▲') : '');

  const renderCell = (row, column) => {
    if (column.key === 'status') {
      return <span data-state={row.status?.state}>{STATE_TEXT[row.status?.state] || 'Not tracked'}</span>;
    }
    if (editing && editing.id === row.id && editing.key === column.key) {
      return (
        <input autoFocus aria-label={`Edit ${column.label} of ${row.name}`} value={editing.text}
          type={column.type === 'date' ? 'date' : 'text'} style={{width: '100%'}}
          onChange={(event) => setEditing({...editing, text: event.target.value})}
          onPaste={(event) => pasteDown(event, row, column.key)}
          onBlur={() => save(row, column.key, editing.text)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') save(row, column.key, editing.text);
            if (event.key === 'Escape') setEditing(null);
          }} />
      );
    }
    const text = column.key === 'name' ? row.name : cellText(row.values?.[column.key]);
    return (
      <button type="button" className="asset-cell" aria-label={`${column.label} of ${row.name}`}
        style={{all: 'unset', cursor: 'text', display: 'block', width: '100%', minHeight: '1.4em'}}
        onClick={() => startEdit(row, column.key)}>
        {text === '' ? <span style={{opacity: 0.6}}>Unknown</span> : text}
      </button>
    );
  };

  return (
    <Box sx={{padding: 2}} data-testid="asset-grid">
      <CommandBinder commands={{
        'asset.add': type && newName.trim() ? addAsset : null, 'asset.delete': selected.length ? removeSelected : null,
        'asset.export': type ? exportCsv : null, 'asset.export.xlsx': type ? exportXlsx : null, 'asset.bulk.apply': bulk ? applyBulk : null,
      }} />
      <Stack sx={{gap: 1.5}}>
        <Box role="tablist" aria-label="Asset types" sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          {types.map((item) => (
            <Button key={item.id} role="tab" aria-selected={item.id === typeId} intent={item.id === typeId ? 'primary' : 'neutral'}
              onClick={() => chooseType(item.id)}>
              {item.name}{typeof item.asset_count === 'number' ? ` (${item.asset_count})` : ''}
            </Button>
          ))}
        </Box>
        {types.length === 0 ? <p style={{margin: 0}}>No asset types yet.</p> : null}
        {type ? (
          <>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label="Search" value={query} onChange={(event) => { setQuery(event.target.value); setOffset(0); }} />
              <Select label="Status" value={status} options={STATES.map(([value, label]) => ({value, label}))}
                onChange={(value) => { setStatus(value); setOffset(0); }} />
              <Select label="Group by" value={groupBy}
                options={[{value: '', label: 'No grouping'}, {value: 'status', label: 'Status'},
                  ...fields.filter((f) => f.type !== 'number').map((f) => ({value: f.key, label: f.label}))]}
                onChange={setGroupBy} />
              <Select label="Saved views" value="" placeholder="Open a view"
                options={Object.keys(views).map((name) => ({value: name, label: name}))} onChange={openView} />
              <TextField label="Save this view as" value={viewName} onChange={(event) => setViewName(event.target.value)} />
              <Button onClick={saveView} disabled={!viewName.trim()}>Save view</Button>
              <a href={client.exportUrl(typeId)} download>Export CSV</a>{' '}
              <a href={client.exportUrl(typeId, 'xlsx')} download>Export Excel</a>
            </Box>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label="New asset name" value={newName} onChange={(event) => setNewName(event.target.value)}
                onKeyDown={(event) => { if (event.key === 'Enter') addAsset(); }} />
              <Button intent="primary" onClick={addAsset} disabled={!newName.trim()}>Add asset</Button>
              <Button onClick={removeSelected} disabled={selected.length === 0}>Delete selected ({selected.length})</Button>
              <Select label="Fill down" value="" placeholder="Fill column from first selected"
                options={fields.map((f) => ({value: f.key, label: f.label}))} disabled={selected.length < 2} onChange={startFill} />
            </Box>
            {message ? <div role={message.kind === 'error' ? 'alert' : 'status'}>{message.text}</div> : null}
            {bulk ? (
              <Box role="region" aria-label="Bulk change preview" sx={{border: '1px solid currentColor', padding: 1}}>
                <strong>{`Set ${fields.find((f) => f.key === bulk.key)?.label || bulk.key} to "${bulk.text}" on ${bulk.preview.assets.length} assets`}</strong>
                <div>{`${bulk.preview.changed} would change, ${bulk.preview.unchanged} already match. Nothing is written until you apply.`}</div>
                <ul style={{margin: '4px 0'}}>
                  {bulk.preview.assets.filter((item) => Object.keys(item.changes).length).slice(0, 20).map((item) => (
                    <li key={item.id}>{`${item.name}: ${Object.entries(item.changes).map(([k, [from, to]]) => `${k} ${from ?? 'unknown'} → ${to ?? 'unknown'}`).join(', ')}`}</li>
                  ))}
                </ul>
                <Button intent="primary" onClick={applyBulk}>Apply to all</Button>
                <Button onClick={() => setBulk(null)}>Cancel</Button>
              </Box>
            ) : null}
            <div style={{overflow: 'auto', maxHeight: '60vh'}}>
              <table aria-label={`${type.name} assets`} style={{borderCollapse: 'collapse', width: '100%'}}>
                <thead>
                  <tr>
                    <th scope="col" style={{position: 'sticky', top: 0, left: 0, zIndex: 3, background: 'inherit'}}>
                      <span style={{position: 'absolute', clip: 'rect(0 0 0 0)'}}>Select</span>
                    </th>
                    {onOpenDetails ? <th scope="col"><span style={{position: 'absolute', clip: 'rect(0 0 0 0)'}}>Details</span></th> : null}
                    {columns.map((column, index) => (
                      <th key={column.key} scope="col" aria-sort={sort === column.key ? (descending ? 'descending' : 'ascending') : 'none'}
                        style={{position: 'sticky', top: 0, textAlign: 'left', background: 'inherit', zIndex: index === 0 ? 3 : 2,
                          ...(index === 0 ? {left: 28} : {})}}>
                        <button type="button" style={{all: 'unset', cursor: 'pointer', fontWeight: 600}} onClick={() => sortBy(column.key)}>
                          {`${column.label}${sortMark(column.key)}`}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {grouped.map((group) => (
                    [group.label !== null ? (
                      <tr key={`g-${group.label}`}><th colSpan={columns.length + (onOpenDetails ? 2 : 1)} scope="colgroup" style={{textAlign: 'left'}}>
                        {`${group.label} (${group.rows.length})`}</th></tr>) : null,
                    ...group.rows.map((row) => (
                      <tr key={row.id} aria-selected={selected.includes(row.id)}>
                        <td style={{position: 'sticky', left: 0, background: 'inherit', zIndex: 1}}>
                          <input type="checkbox" aria-label={`Select ${row.name}`} checked={selected.includes(row.id)}
                            onChange={() => {}} onClick={(event) => toggle(row, event)} />
                        </td>
                        {onOpenDetails ? (
                          <td><Button aria-label={`Details of ${row.name}`} onClick={() => onOpenDetails(row)}>Details</Button></td>) : null}
                        {columns.map((column, index) => (
                          <td key={column.key} style={index === 0 ? {position: 'sticky', left: 28, background: 'inherit', zIndex: 1} : undefined}>
                            {renderCell(row, column)}
                          </td>
                        ))}
                      </tr>
                    ))]
                  ))}
                  {rows.length === 0 ? <tr><td colSpan={columns.length + (onOpenDetails ? 2 : 1)}>No assets match.</td></tr> : null}
                </tbody>
              </table>
            </div>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'center'}}>
              <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button>
              <span>{total === 0 ? '0 assets' : `${offset + 1} to ${Math.min(offset + PAGE, total)} of ${total}`}</span>
              <Button disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>Next</Button>
            </Box>
          </>
        ) : null}
      </Stack>
    </Box>
  );
}

AssetGrid.propTypes = {client: PropTypes.object.isRequired, typeId: PropTypes.string, onTypeChange: PropTypes.func,
  onChanged: PropTypes.func, onOpenDetails: PropTypes.func, onTypesLoaded: PropTypes.func};
