/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Draft a display with AI (docs/ANALYTICS_MODULE.md AN-AI-01). Optional, off until the administrator turns it on. Only the names and types of the columns and your request are sent, never
 * rows. You choose the provider and type your key for this request: it is kept in this dialog's memory only and is never stored. A draft is only a suggestion: it opens in the
 * display editor, and nothing is saved or approved until you save it.
 */

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {draftLines, diffLines, emptyProvider, pickable, providerFromState, providerProblems, stateFromProvider} from './aiModel';

const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const row = {display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'};
const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};

export function AiDraftDialog({open, job, client, onClose, onOpenDraft, onProvidersChanged}) {
  const [catalog, setCatalog] = useState(null);
  const [view, setView] = useState('draft');                  // draft | providers | edit
  const [providerId, setProviderId] = useState('');
  const [model, setModel] = useState('');
  const [key, setKey] = useState('');                         // in memory only; cleared when the dialog closes
  const [prompt, setPrompt] = useState('');
  const [result, setResult] = useState(null);
  const [form, setForm] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const c = await client.aiProviders();
    setCatalog(c);
    if (onProvidersChanged) onProvidersChanged(c);
    return c;
  }, [client, onProvidersChanged]);

  useEffect(() => {
    if (!open) { setKey(''); return; }                         // the key never outlives the dialog
    setError(''); setView('draft'); setResult(null); setForm(null);
    load().then((c) => {
      const first = pickable(c.items).find((p) => p.available);
      if (first) { setProviderId(first.id); setModel(first.default_model || ''); }
    }).catch((e) => setError(e.message));
  }, [open, load]);

  const providers = pickable(catalog?.items);
  const provider = providers.find((p) => p.id === providerId);
  const needsKey = provider ? provider.needs_key : true;
  const canDraft = !busy && provider?.available && prompt.trim() && model.trim() && (!needsKey || key.trim());

  const run = async (fn) => { setBusy(true); setError(''); try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); } };
  const draft = () => run(async () => { setResult(await client.aiDraft(job.job_id, {prompt: prompt.trim(), provider: providerId, model: model.trim()}, key.trim())); });
  const formProblems = form ? providerProblems(form) : [];

  let body;
  let actions = <Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>;
  let title = `${gettext('Draft with AI')}: ${job?.name || ''}`;
  if (view === 'edit' && form) {
    title = form.id && (catalog?.items || []).some((p) => p.id === form.id && !p.builtin) ? `${gettext('Edit')}: ${form.id}` : gettext('New provider');
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('A provider is a family (how to talk to it), an address and the models. It holds no key. Where the server may connect is set by the administrator: an address that is not allowed is shown as unavailable.')}</Banner>
        <Box sx={row}>
          <TextField label={gettext('Id')} value={form.id} onChange={(e) => setForm({...form, id: e.target.value})} />
          <TextField label={gettext('Name')} value={form.label} onChange={(e) => setForm({...form, label: e.target.value})} />
        </Box>
        <Select label={gettext('Family (how it is spoken to)')} value={form.family} onChange={(v) => setForm({...form, family: v})} options={(catalog?.families || []).map((f) => ({value: f.id, label: f.label}))} />
        <TextField label={gettext('Base address')} value={form.baseUrl} onChange={(e) => setForm({...form, baseUrl: e.target.value})} />
        <TextField label={gettext('Models (separated by commas)')} value={form.models} onChange={(e) => setForm({...form, models: e.target.value})} />
        <Box sx={row}>
          <TextField label={gettext('Default model')} value={form.defaultModel} onChange={(e) => setForm({...form, defaultModel: e.target.value})} />
          <TextField label={gettext('Timeout (seconds)')} value={String(form.timeout)} onChange={(e) => setForm({...form, timeout: e.target.value})} />
          <TextField label={gettext('Maximum tokens')} value={String(form.maxTokens)} onChange={(e) => setForm({...form, maxTokens: e.target.value})} />
        </Box>
        <TextField label={gettext('Extra headers (not secret; one per line: Name: value)')} value={form.headers} multiline onChange={(e) => setForm({...form, headers: e.target.value})} />
        {formProblems.length > 0 && <Box sx={hint}>{formProblems.join(' ')}</Box>}
      </Stack>
    );
    actions = (<><Button onClick={() => { setView('providers'); setForm(null); }}>{gettext('Cancel')}</Button>
      <Button intent="primary" disabled={busy || formProblems.length > 0} onClick={() => run(async () => { await client.saveAiProvider(providerFromState(form)); await load(); setView('providers'); setForm(null); })}>{gettext('Save provider')}</Button></>);
  } else if (view === 'providers') {
    title = gettext('AI providers');
    body = (
      <Stack gap="standard">
        <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Providers')}>
          <thead><tr>{[gettext('Name'), gettext('Family'), gettext('Address'), gettext('Available'), ''].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
          <tbody>{providers.map((p) => (
            <tr key={p.id}>
              <td style={cell}>{p.label}{p.builtin ? '' : ` (${gettext('yours')})`}</td><td style={cell}>{p.family}</td><td style={cell}>{p.base_url}</td>
              <td style={cell}>{p.available ? gettext('yes') : p.reason}</td>
              <td style={cell}>{!p.builtin && (<>
                <Button aria-label={`${gettext('Edit')} ${p.id}`} onClick={() => { setForm(stateFromProvider(p)); setView('edit'); }}>{gettext('Edit')}</Button>
                <Button aria-label={`${gettext('Remove')} ${p.id}`} intent="danger" disabled={busy} onClick={() => run(async () => { await client.removeAiProvider(p.id); await load(); })}>{gettext('Remove')}</Button></>)}</td>
            </tr>))}
          </tbody>
        </Box>
        <Box><Button onClick={() => { setForm(emptyProvider()); setView('edit'); }}>{gettext('Add a provider')}</Button></Box>
      </Stack>
    );
    actions = <Button intent="primary" onClick={() => setView('draft')}>{gettext('Back')}</Button>;
  } else {
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('Only the names and types of the columns and your request are sent to the provider, never rows. Your key is used for this request only and is never stored. A draft is a suggestion: you review it in the display editor, and nothing is saved until you save it.')}</Banner>
        {catalog && !catalog.enabled && <Banner status="warning">{catalog.reason}</Banner>}
        <Box sx={row}>
          <Select label={gettext('Provider')} value={providerId} onChange={(v) => { setProviderId(v); setModel(providers.find((p) => p.id === v)?.default_model || ''); setResult(null); }}
            options={[{value: '', label: gettext('(choose)')}, ...providers.map((p) => ({value: p.id, label: `${p.label}${p.available ? '' : ` (${gettext('unavailable')})`}`}))]} />
          {provider?.models?.length > 0
            ? <Select label={gettext('Model')} value={model} onChange={setModel} options={provider.models.map((m) => ({value: m, label: m}))} />
            : <TextField label={gettext('Model')} value={model} onChange={(e) => setModel(e.target.value)} />}
        </Box>
        {provider && !provider.available && <Box sx={hint}>{provider.reason}</Box>}
        {needsKey && (
          <TextField label={gettext('Your key for this provider (not stored)')} type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} />
        )}
        <TextField label={gettext('What do you want to see?')} value={prompt} multiline onChange={(e) => setPrompt(e.target.value)} />
        <Box sx={row}>
          <Button intent="primary" disabled={!canDraft} onClick={draft}>{gettext('Draft')}</Button>
          <Button disabled={busy} onClick={() => setView('providers')}>{gettext('Providers')}</Button>
        </Box>
        {result && (result.matches || []).length > 0 && (
          <Box>
            <Box sx={{fontWeight: 600}}>{gettext('Existing displays that look like your request')}</Box>
            {result.matches.map((m) => <Box key={m.name} sx={hint}>{`${m.name} (${m.chart_type}, ${m.datasource})`}</Box>)}
          </Box>
        )}
        {result && result.draft && (
          <Box>
            <Box sx={{fontWeight: 600}}>{gettext('Draft')}</Box>
            {draftLines(result.draft).map((l, i) => <Box key={i} sx={{fontSize: '0.8125rem'}}>{l}</Box>)}
            {result.diff && <Box sx={hint}>{`${gettext('A display with this name exists. It would change')}: ${diffLines(result.diff).join('; ') || gettext('nothing')}`}</Box>}
            <Box sx={{mt: 1}}><Button intent="primary" onClick={() => { const d = result.draft; setKey(''); onClose(); onOpenDraft(d); }}>{gettext('Review in the display editor')}</Button></Box>
          </Box>
        )}
        {result && !result.draft && <Banner status="warning">{`${gettext('No usable draft')}: ${(result.problems || []).join(' ')}`}</Banner>}
      </Stack>
    );
  }
  return <Dialog open={open} title={title} size="large" busy={busy} validationError={error} onClose={onClose} actions={actions}>{body}</Dialog>;
}

AiDraftDialog.propTypes = {open: PropTypes.bool, job: PropTypes.object, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired,
  onOpenDraft: PropTypes.func.isRequired, onProvidersChanged: PropTypes.func};
