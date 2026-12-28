/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Markdown documents of a project (docs/DESIGN_PLANNING.md DP-DOC-04, 05, 07, DP-D3, DP-D23): write with formatting buttons and a live preview, link to models, cubes,
// screens, documents and dictionary entries with [[kind:name]] (a link that does not resolve says broken and why), publish through the Reporting writers and search.
// The host reads the text into blocks and resolves the links; this block draws what it returns as elements, never as markup.

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField, TextArea} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import ProjectAssetClient from '../../projects/ProjectAssetClient';
import {applyFormat, documentRequest, DOCUMENT_TYPE, FORMATS, insertLink, LINK_KINDS, PUBLISH_FORMATS} from './documentsModel';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

function Inline({nodes, links}) {
  return (nodes || []).map((n, i) => {
    if (n.t === 'text') return n.text;
    if (n.t === 'code') return <code key={i}>{n.text}</code>;
    if (n.t === 'bold') return <strong key={i}><Inline nodes={n.children} links={links} /></strong>;
    if (n.t === 'italic') return <em key={i}><Inline nodes={n.children} links={links} /></em>;
    if (n.t === 'link') return <a key={i} href={n.url} target="_blank" rel="noopener noreferrer"><Inline nodes={n.children} links={links} /></a>;
    if (n.t === 'ref') {
      const found = links?.[`${n.kind}:${n.name}`];
      return found?.state === 'ok'
        ? <span key={i} data-link="ok" title={`${n.kind}: ${n.name}`} style={{textDecoration: 'underline dotted'}}>{n.name}</span>
        : <span key={i} data-link="broken" title={found?.reason || ''} style={{color: 'var(--sr-danger, #b3261e)', textDecoration: 'line-through'}}>{n.name} ({gettext('broken')})</span>;
    }
    return null;
  });
}

export function Preview({blocks, links}) {
  return (
    <div data-testid="document-preview">
      {(blocks || []).map((b, i) => {
        if (b.t === 'heading') { const H = `h${Math.min(b.level, 6)}`; return <H key={i}><Inline nodes={b.children} links={links} /></H>; }
        if (b.t === 'paragraph') return <p key={i}><Inline nodes={b.children} links={links} /></p>;
        if (b.t === 'quote') return <blockquote key={i}><Inline nodes={b.children} links={links} /></blockquote>;
        if (b.t === 'code') return <pre key={i}><code>{b.text}</code></pre>;
        if (b.t === 'rule') return <hr key={i} />;
        if (b.t === 'list') {
          const L = b.ordered ? 'ol' : 'ul';
          return <L key={i}>{b.items.map((it, j) => <li key={j} style={{marginLeft: it.depth * 16}}><Inline nodes={it.children} links={links} /></li>)}</L>;
        }
        if (b.t === 'table') {
          return (
            <table key={i} style={{borderCollapse: 'collapse'}}>
              <thead><tr>{b.columns.map((c, j) => <th key={j} style={{border: '1px solid var(--sr-border-subtle)', padding: '2px 6px'}}><Inline nodes={c} links={links} /></th>)}</tr></thead>
              <tbody>{b.rows.map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k} style={{border: '1px solid var(--sr-border-subtle)', padding: '2px 6px'}}><Inline nodes={c} links={links} /></td>)}</tr>)}</tbody>
            </table>
          );
        }
        return null;
      })}
    </div>
  );
}
Preview.propTypes = {blocks: PropTypes.array, links: PropTypes.object};

function download(done) {
  const bytes = Uint8Array.from(atob(done.data_base64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], {type: done.content_type}));
  const a = document.createElement('a');
  a.href = url; a.download = done.filename; a.click();
  URL.revokeObjectURL(url);
}

export default function DocumentsPanel({client, assets = null}) {
  const projectsApi = useMemo(() => assets || new ProjectAssetClient(), [assets]);
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [list, setList] = useState([]);
  const [assetId, setAssetId] = useState('');
  const [version, setVersion] = useState(0);
  const [name, setName] = useState('');
  const [text, setText] = useState('');
  const [saved, setSaved] = useState(JSON.stringify({name: '', text: ''}));
  const [shown, setShown] = useState(null);
  const [problem, setProblem] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(null);
  const [linkKind, setLinkKind] = useState('model');
  const [linkName, setLinkName] = useState('');
  const area = useRef(null);
  const dirty = JSON.stringify({name, text}) !== saved;

  const loadList = useCallback(async (id) => {
    const state = await projectsApi.project(id);
    setList((state.assets || []).filter((a) => a.asset_type === DOCUMENT_TYPE));
  }, [projectsApi]);

  useEffect(() => {
    let live = true;
    projectsApi.listProjects().then((got) => {
      if (!live) return;
      const items = Array.isArray(got) ? got : (got?.projects || []);
      setProjects(items);
      setProjectId((now) => now || items[0]?.project_id || '');
    }).catch((e) => live && setProblem(why(e)));
    return () => { live = false; };
  }, [projectsApi]);

  useEffect(() => {
    if (!projectId) return;
    setAssetId(''); setVersion(0); setName(''); setText(''); setSaved(JSON.stringify({name: '', text: ''})); setResults(null);
    loadList(projectId).catch((e) => setProblem(why(e)));
  }, [projectId, loadList]);

  useEffect(() => {
    if (!projectId) return undefined;
    let live = true;
    const timer = setTimeout(() => {
      client.documentsPreview(projectId, {text}).then((got) => live && setShown(got)).catch((e) => live && setProblem(why(e)));
    }, 350);
    return () => { live = false; clearTimeout(timer); };
  }, [client, projectId, text]);

  const perform = async (work) => {
    setBusy(true); setProblem(''); setNotice('');
    try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); }
  };

  const openDoc = (id) => perform(async () => {
    const got = await projectsApi.asset(projectId, id);
    setAssetId(id); setVersion(got.version); setName(got.name); setText(got.content.text);
    setSaved(JSON.stringify({name: got.name, text: got.content.text}));
  });

  const startNew = () => { setAssetId(''); setVersion(0); setName(''); setText(''); setSaved(JSON.stringify({name: '', text: ''})); };

  const save = () => perform(async () => {
    const id = assetId || crypto.randomUUID();
    const got = await projectsApi.saveAsset(projectId, id, documentRequest(name, text, version));
    setAssetId(id); setVersion(got.version); setSaved(JSON.stringify({name, text}));
    await loadList(projectId);
    setNotice(gettext('Saved version %s.').replace('%s', got.version));
  });

  const format = (id) => {
    const el = area.current;
    const start = el ? el.selectionStart : text.length;
    const end = el ? el.selectionEnd : text.length;
    setText(applyFormat(text, start, end, id).text);
  };

  const addLink = () => {
    if (!linkName.trim()) return;
    const el = area.current;
    const at = el ? el.selectionStart : text.length;
    setText(insertLink(text, at, el ? el.selectionEnd : at, linkKind, linkName.trim()).text);
    setLinkName('');
  };

  const publish = (fmt) => perform(async () => {
    if (!assetId || dirty) throw new Error(gettext('Save the document before publishing it.'));
    const done = await client.documentsPublish(projectId, {document_id: assetId, format: fmt});
    download(done);
    setNotice(gettext('Wrote %s. Nothing was sent.').replace('%s', done.filename));
  });

  const search = () => perform(async () => {
    const got = await client.documentsSearch(projectId, {q: query});
    setResults(got.results || []);
  });

  const broken = shown?.broken || [];
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1, overflow: 'auto'}} data-testid="documents-panel">
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Project')} value={projectId} onChange={setProjectId}
          options={projects.length ? projects.map((p) => ({value: p.project_id, label: p.name || p.project_id})) : [{value: '', label: gettext('No project yet')}]} />
        <Select label={gettext('Document')} value={assetId} onChange={(v) => (v ? openDoc(v) : startNew())}
          options={[{value: '', label: gettext('New document')}, ...list.map((a) => ({value: a.asset_id, label: a.name}))]} />
        <TextField label={gettext('Document name')} value={name} onChange={(e) => setName(e.target.value)} />
        <Button disabled={busy || !name.trim() || !dirty} onClick={save}>{gettext('Save')}</Button>
        {PUBLISH_FORMATS.map(([id, label]) => <Button key={id} disabled={busy || !assetId || dirty} onClick={() => publish(id)}>{label}</Button>)}
      </Box>
      <Box sx={{display: 'flex', gap: 0.5, flexWrap: 'wrap', alignItems: 'flex-end'}}>
        {Object.entries(FORMATS).map(([id, f]) => <Button key={id} onClick={() => format(id)} aria-label={f.label}>{f.label}</Button>)}
        <Select label={gettext('Link to')} value={linkKind} onChange={setLinkKind} options={LINK_KINDS.map((k) => ({value: k, label: k}))} />
        <TextField label={gettext('Link name')} value={linkName} onChange={(e) => setLinkName(e.target.value)} />
        <Button disabled={!linkName.trim()} onClick={addLink}>{gettext('Insert link')}</Button>
      </Box>
      {problem ? <div role="alert">{problem}</div> : null}
      {notice ? <div role="status">{notice}</div> : null}
      <Box sx={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1}}>
        <TextArea rows={22} value={text} onChange={(e) => setText(e.target.value)} inputProps={{'aria-label': gettext('Document text'), ref: area}} />
        <div>
          <Preview blocks={shown?.blocks} links={shown?.links} />
          {broken.length ? <div role="status" data-testid="broken-links">{gettext('Broken links')}: {broken.join(', ')}</div> : null}
        </div>
      </Box>
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
        <TextField label={gettext('Search documents and dictionary')} value={query} onChange={(e) => setQuery(e.target.value)} />
        <Button disabled={busy || query.trim().length < 2} onClick={search}>{gettext('Search')}</Button>
      </Box>
      {results ? (results.length ? (
        <ul data-testid="document-results">{results.map((r, i) => <li key={i}>{r.title} ({r.where}): {r.excerpt}</li>)}</ul>
      ) : <div>{gettext('Nothing found.')}</div>) : null}
    </Box>
  );
}
DocumentsPanel.propTypes = {client: PropTypes.object.isRequired, assets: PropTypes.object};
