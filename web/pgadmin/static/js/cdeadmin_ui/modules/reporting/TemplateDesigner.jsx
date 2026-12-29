/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The report template designer (docs/REPORTING.md RP-TPL-01 to 13; docs/UI_REPORTING_SCREENS.md). A template is built from typed blocks without typing
// code: headings, text with picked fields, tables over sample data or Project Manager assets, charts, images, prompted fields, conditions and repeats.
// Parameters, the page (style, header and footer, classification) and a small sample data set are set on their own tabs, and the preview shows the
// template as a document with sample or real data. The host validates and keeps everything (report_templates/); this screen only builds the request.
// Status and version: WIP, DRAFT, PENDING, APPROVED; approval needs its own permission and a second person. Charts and the other formats are later work.

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import BlockForm from './BlockEditors';
import SegmentsEditor from './SegmentsEditor';
import {CommandBinder} from './reportCommands';
import {reportSelection, useReportSelection} from './reportSelection';
import {reportError} from './reportClient';
import SpreadsheetImports from './SpreadsheetImports';
import {BLOCK_LABELS, STATUS_WORDS, addBlock, duplicateBlock, moveBlock, newBlock, newSample, removeBlock, renameSample, samplesInUse, sameTemplate,
  segmentsText, statusActions, typesInside, updateBlock, locateBlock} from './templateModel';

const tabs = () => [['blocks', gettext('Blocks')], ['parameters', gettext('Parameters')], ['page', gettext('Page')], ['samples', gettext('Sample data')], ['preview', gettext('Preview')]];
const PARAM_TYPES = ['text', 'number', 'date', 'period', 'choice', 'person', 'asset_type'];

function blockSummary(template, block) {
  switch (block.type) {
  case 'heading': return segmentsText(template, block.text, {});
  case 'text': return segmentsText(template, block.content, {}).slice(0, 80);
  case 'table': return `${block.columns.length} ${gettext('columns')}`;
  case 'prompt': return block.label;
  case 'chart': return block.alt || gettext('no alternative text yet');
  default: return '';
  }
}

function BlockList({blocks, path, template, catalog, inRepeat, editable, onTree, selectedId, onSelect}) {
  const fullPath = (i) => [...path, i];
  return (
    <Box role="list" aria-label={path.length ? gettext('Blocks inside') : gettext('Blocks')} sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
      {blocks.map((block, i) => {
        const here = fullPath(i);
        const holds = ['conditional', 'repeat'].includes(block.type);
        return (
          <Box key={block.id} role="listitem" aria-label={`${BLOCK_LABELS[block.type]} ${i + 1}`} aria-current={selectedId === block.id ? 'true' : undefined}
            sx={{border: '1px solid', borderColor: selectedId === block.id ? 'primary.main' : 'var(--sr-border-subtle)', boxShadow: selectedId === block.id ? '0 0 0 2px var(--sr-focus, #2563eb)' : 'none', padding: 1, borderRadius: 1}}>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', cursor: 'pointer'}} onClick={() => onSelect && onSelect(block.id)}>
              <strong>{BLOCK_LABELS[block.type]}</strong>
              <span style={{opacity: 0.7, flex: 1}}>{blockSummary(template, block)}{block.sensitive ? ` · ${gettext('sensitive')}` : ''}</span>
              {editable ? (
                <>
                  <Button aria-label={`${gettext('Move')} ${BLOCK_LABELS[block.type]} ${i + 1} ${gettext('up')}`} disabled={i === 0} onClick={() => onTree((tree) => moveBlock(tree, here, -1))}>{gettext('Up')}</Button>
                  <Button aria-label={`${gettext('Move')} ${BLOCK_LABELS[block.type]} ${i + 1} ${gettext('down')}`} disabled={i === blocks.length - 1} onClick={() => onTree((tree) => moveBlock(tree, here, 1))}>{gettext('Down')}</Button>
                  <Button aria-label={`${gettext('Duplicate')} ${BLOCK_LABELS[block.type]} ${i + 1}`} onClick={() => onTree((tree) => duplicateBlock(tree, here))}>{gettext('Duplicate')}</Button>
                  <Button aria-label={`${gettext('Remove')} ${BLOCK_LABELS[block.type]} ${i + 1}`} onClick={() => onTree((tree) => removeBlock(tree, here))}>{gettext('Remove')}</Button>
                </>) : null}
            </Box>
            <Box sx={{marginTop: 1, pointerEvents: editable ? 'auto' : 'none', opacity: editable ? 1 : 0.7}}>
              <BlockForm block={block} template={template} catalog={catalog} inRepeat={inRepeat}
                patch={(patch) => onTree((tree) => updateBlock(tree, here, patch))} />
            </Box>
            {holds ? (
              <Box sx={{marginLeft: 3, marginTop: 1}}>
                <BlockList blocks={block.blocks} path={here} template={template} catalog={catalog} inRepeat={inRepeat || block.type === 'repeat'} editable={editable} onTree={onTree} selectedId={selectedId} onSelect={onSelect} />
                {editable ? (
                  <Select aria-label={`${gettext('Add a block inside')} ${BLOCK_LABELS[block.type]} ${i + 1}`} value="" placeholder={gettext('Add a block inside')}
                    options={typesInside(here, block, inRepeat).map((type) => ({value: type, label: BLOCK_LABELS[type]}))}
                    onChange={(type) => onTree((tree) => addBlock(tree, here, newBlock(type, {samples: template.samples})))} />) : null}
              </Box>) : null}
          </Box>);
      })}
    </Box>
  );
}
BlockList.propTypes = {blocks: PropTypes.array.isRequired, path: PropTypes.array.isRequired, template: PropTypes.object.isRequired, catalog: PropTypes.object,
  inRepeat: PropTypes.bool, editable: PropTypes.bool, onTree: PropTypes.func.isRequired, selectedId: PropTypes.string, onSelect: PropTypes.func};

function ParametersTab({template, editable, set}) {
  const params = template.parameters;
  const change = (i, patch) => set({parameters: params.map((p, j) => (j === i ? {...p, ...patch} : p))});
  return (
    <Stack sx={{gap: 1}}>
      <p style={{margin: 0}}>{gettext('Parameters are asked for when a report is made and can be used in text and by tables. A report has one data time; parameters choose what it covers.')}</p>
      {params.map((p, i) => (
        <Box key={i} role="group" aria-label={`${gettext('Parameter')} ${i + 1}`} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Key')} value={p.key} disabled={!editable} onChange={(event) => change(i, {key: event.target.value})} />
          <TextField label={gettext('Label')} value={p.label} disabled={!editable} onChange={(event) => change(i, {label: event.target.value})} />
          <Select label={gettext('Type')} value={p.type} disabled={!editable} options={PARAM_TYPES.map((t) => ({value: t, label: t}))} onChange={(type) => change(i, {type})} />
          {p.type === 'choice' ? <TextField label={gettext('Choices (comma separated)')} value={(p.choices || []).join(', ')} disabled={!editable}
            onChange={(event) => change(i, {choices: event.target.value.split(',').map((c) => c.trim()).filter(Boolean)})} /> : null}
          <TextField label={gettext('Default')} value={p.default || ''} disabled={!editable} onChange={(event) => change(i, {default: event.target.value || null})} />
          <label><input type="checkbox" aria-label={`${gettext('Parameter')} ${i + 1} ${gettext('is required')}`} checked={p.required} disabled={!editable} onChange={(event) => change(i, {required: event.target.checked})} /> {gettext('required')}</label>
          {editable ? <Button aria-label={`${gettext('Remove parameter')} ${i + 1}`} onClick={() => set({parameters: params.filter((_, j) => j !== i)})}>{gettext('Remove')}</Button> : null}
        </Box>))}
      {editable ? <Box><Button onClick={() => set({parameters: [...params, {key: `param${params.length + 1}`, label: `${gettext('Parameter')} ${params.length + 1}`, type: 'text', required: false, default: null}]})}>{gettext('Add parameter')}</Button></Box> : null}
    </Stack>
  );
}
ParametersTab.propTypes = {template: PropTypes.object.isRequired, editable: PropTypes.bool, set: PropTypes.func.isRequired};

function PageTab({template, catalog, editable, set}) {
  const style = template.style;
  const patchStyle = (patch) => set({style: {...style, ...patch}});
  const band = (which) => ['left', 'centre', 'right'].map((side) => (
    <SegmentsEditor key={`${which}${side}`} label={`${which === 'header' ? gettext('Header') : gettext('Footer')} ${side}`} template={template} footer value={template[which][side]}
      onChange={(value) => set({[which]: {...template[which], [side]: value}})} />));
  return (
    <fieldset disabled={!editable} style={{border: 0, padding: 0, margin: 0}}>
      <Stack sx={{gap: 1.5}}>
        <Select label={gettext('Classification')} value={template.classification || ''} options={[{value: '', label: gettext('None')}, ...(catalog?.classifications || []).map((c) => ({value: c, label: c}))]}
          onChange={(value) => set({classification: value || null})} />
        <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'flex-end'}}>
          <TextField label={gettext('Body size (pt)')} value={String(style.body_size)} onChange={(event) => patchStyle({body_size: Number(event.target.value) || style.body_size})} />
          <TextField label={gettext('Text colour')} value={style.colour} onChange={(event) => patchStyle({colour: event.target.value})} />
          <Select label={gettext('Spacing')} value={style.spacing} options={['compact', 'normal', 'relaxed'].map((s) => ({value: s, label: s}))} onChange={(spacing) => patchStyle({spacing})} />
          <TextField label={gettext('Sans-serif font')} value={style.sans} onChange={(event) => patchStyle({sans: event.target.value})} />
          <TextField label={gettext('Serif font')} value={style.serif} onChange={(event) => patchStyle({serif: event.target.value})} />
        </Box>
        <p style={{margin: 0, opacity: 0.8}}>{gettext('The header and footer are kept with the template. Page numbers and the layout of these bands apply when the paginated formats (PDF, Word, OpenDocument) are built; the HTML and Markdown preview shows the report facts in a line at the top and the end.')}</p>
        {band('header')}
        {band('footer')}
      </Stack>
    </fieldset>
  );
}
PageTab.propTypes = {template: PropTypes.object.isRequired, catalog: PropTypes.object, editable: PropTypes.bool, set: PropTypes.func.isRequired};

const toTsv = (sample) => [sample.columns.join('\t'), ...sample.rows.map((r) => r.join('\t'))].join('\n');
function fromTsv(text) {
  const lines = text.replace(/\r\n?/g, '\n').split('\n').filter((l) => l.length);
  const columns = (lines[0] || '').split('\t').map((c) => c.trim());
  return {columns, rows: lines.slice(1).map((l) => { const cells = l.split('\t'); return columns.map((_, i) => cells[i] ?? ''); })};
}

function SamplesTab({client, template, editable, set, setTemplate}) {
  const names = Object.keys(template.samples);
  const used = samplesInUse(template);
  const [texts, setTexts] = useState({});
  return (
    <Stack sx={{gap: 1.5}}>
      <p style={{margin: 0}}>{gettext('A small sample data set travels with the template so a preview can show something before real data is chosen. It is marked as sample in the preview. Type or paste tab-separated rows; the first line names the columns (up to 20 columns and 50 rows).')}</p>
      {names.map((name) => (
        <Box key={name} role="group" aria-label={`${gettext('Sample data')} ${name}`} sx={{display: 'flex', flexDirection: 'column', gap: 0.5}}>
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <TextField label={gettext('Name')} value={name} disabled={!editable} onChange={(event) => setTemplate((t) => renameSample(t, name, event.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_')))} />
            {editable ? <Button aria-label={`${gettext('Remove sample data')} ${name}`} disabled={used.has(name)} onClick={() => set({samples: Object.fromEntries(names.filter((n) => n !== name).map((n) => [n, template.samples[n]]))})}>{gettext('Remove')}</Button> : null}
            {used.has(name) ? <span style={{opacity: 0.7}}>{gettext('used by a block')}</span> : null}
          </Box>
          <textarea aria-label={`${gettext('Rows of sample data')} ${name}`} rows={5} disabled={!editable} value={texts[name] ?? toTsv(template.samples[name])}
            onChange={(event) => { setTexts({...texts, [name]: event.target.value}); set({samples: {...template.samples, [name]: fromTsv(event.target.value)}}); }} />
        </Box>))}
      {editable && names.length < 10 ? <Box><Button onClick={() => set({samples: {...template.samples, [`sample_${names.length + 1}`]: newSample()}})}>{gettext('Add sample data')}</Button></Box> : null}
      <SpreadsheetImports client={client} template={template} editable={editable} set={set} />
    </Stack>
  );
}
SamplesTab.propTypes = {client: PropTypes.object.isRequired, template: PropTypes.object.isRequired, editable: PropTypes.bool, set: PropTypes.func.isRequired, setTemplate: PropTypes.func.isRequired};

function PreviewTab({client, template, record}) {
  const [mode, setMode] = useState('sample');
  const [values, setValues] = useState({});
  const [sensitive, setSensitive] = useState(false);
  const [result, setResult] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const show = async () => {
    setBusy(true); setMessage(null);
    try { setResult(await client.preview(template, {parameters: values, mode, includeSensitive: sensitive, version: record.version})); } catch (error) {
      const e = reportError(error);
      setMessage(`${e.message}${e.path ? ` (${e.path})` : ''}`);
    }
    setBusy(false);
  };
  return (
    <Stack sx={{gap: 1}}>
      <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Data')} value={mode} options={[{value: 'sample', label: gettext('Sample data')}, {value: 'data', label: gettext('Real data (what you may read)')}]} onChange={setMode} />
        {template.parameters.map((p) => (
          <TextField key={p.key} label={p.label} value={values[p.key] ?? p.default ?? ''} onChange={(event) => setValues({...values, [p.key]: event.target.value})} />))}
        <label><input type="checkbox" aria-label={gettext('Include sensitive blocks')} checked={sensitive} onChange={(event) => setSensitive(event.target.checked)} /> {gettext('include sensitive blocks')}</label>
        <Button intent="primary" onClick={show} disabled={busy}>{gettext('Show preview')}</Button>
      </Box>
      {message ? <div role="alert">{message}</div> : null}
      {result ? (
        <>
          <div role="status">{`${result.found.gaps} ${result.found.gaps === 1 ? gettext('gap') : gettext('gaps')}, ${result.found.prompts} ${result.found.prompts === 1 ? gettext('prompted field') : gettext('prompted fields')}, ${result.sensitive.length} ${result.sensitive.length === 1 ? gettext('sensitive block') : gettext('sensitive blocks')}${result.needed_prompts.length ? `, ${result.needed_prompts.length} ${gettext('needed before sending')}` : ''}.`}</div>
          {result.found.notes.map((n) => <div key={n} style={{opacity: 0.8}}>{n}</div>)}
          <iframe title={gettext('Report preview')} sandbox="" srcDoc={result.html} style={{width: '100%', minHeight: 480, border: '1px solid var(--sr-border-subtle)', background: '#fff'}} />
        </>) : null}
    </Stack>
  );
}
PreviewTab.propTypes = {client: PropTypes.object.isRequired, template: PropTypes.object.isRequired, record: PropTypes.object.isRequired};

export default function TemplateDesigner({client, templateId, catalog, onChanged, onOpen, onClose}) {
  const [record, setRecord] = useState(null);
  const [draft, setDraft] = useState(null);
  const [tab, setTab] = useState('blocks');
  const selection = useReportSelection();
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState('');
  const [copyName, setCopyName] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(async () => {
    try {
      const fresh = await client.get(templateId);
      setRecord(fresh); setDraft(fresh.template); setMessage(null);
    } catch (error) { setMessage({kind: 'error', text: reportError(error).message}); }
  }, [client, templateId]);
  useEffect(() => { setRecord(null); setDraft(null); setConfirmDelete(false); setCopyName(null); reportSelection.set({blockId: null}); load(); }, [load]);

  const dirty = useMemo(() => Boolean(record && draft && !sameTemplate(record.template, draft)), [record, draft]);
  if (!record || !draft) return <Box sx={{padding: 2}}>{message ? <div role="alert">{message.text}</div> : gettext('Loading...')}</Box>;

  const editable = record.can_edit && record.status !== 'PENDING';
  const set = (patch) => setDraft((t) => ({...t, ...patch}));
  const onTree = (fn) => setDraft((t) => ({...t, blocks: fn(t.blocks)}));
  const guard = async (work, ok) => {
    setBusy(true); setMessage(null);
    try { await work(); if (ok) setMessage({kind: 'info', text: ok}); } catch (error) {
      const e = reportError(error);
      setMessage({kind: 'error', text: `${e.message}${e.path ? ` (${e.path})` : ''}`});
    }
    setBusy(false);
  };
  const save = () => guard(async () => { const saved = await client.save(templateId, draft, record.revision); setRecord({...saved, can_edit: record.can_edit, can_approve: record.can_approve}); setDraft(saved.template); onChanged?.(); }, gettext('Saved.'));
  const move = (to) => guard(async () => { const next = await client.setStatus(templateId, to, record.revision); setRecord({...next, can_edit: record.can_edit, can_approve: record.can_approve}); setDraft(next.template); onChanged?.(); });
  const duplicate = () => guard(async () => { const copy = await client.duplicate(templateId, copyName); setCopyName(null); onChanged?.(); onOpen?.(copy.id); });
  const remove = () => guard(async () => { await client.remove(templateId, record.revision); onChanged?.(); onClose?.(); });
  const actions = statusActions(record.status, {canEdit: record.can_edit, canApprove: record.can_approve});
  const where = selection.blockId ? locateBlock(draft.blocks, selection.blockId) && {id: selection.blockId, ...locateBlock(draft.blocks, selection.blockId)} : null;

  return (
    <Box sx={{padding: 2}} data-testid="template-designer">
      <CommandBinder commands={{
        'template.save': editable && dirty && !busy ? save : null, 'template.preview': () => setTab('preview'), 'template.blocks': () => setTab('blocks'),
        'template.copy': record.can_edit ? () => setCopyName(`${draft.name} ${gettext('(copy)')}`) : null, 'template.export': () => window.location.assign(client.exportUrl(templateId)),
        'template.status': actions.length && !dirty && !busy ? () => move(actions[0].to) : null,
        'template.block.up': editable && where && where.index > 0 ? () => onTree((tree) => moveBlock(tree, where.path, -1)) : null,
        'template.block.down': editable && where && where.index < where.count - 1 ? () => onTree((tree) => moveBlock(tree, where.path, 1)) : null,
        'template.block.remove': editable && where ? () => { onTree((tree) => removeBlock(tree, where.path)); reportSelection.set({blockId: null}); } : null}} />
      <Stack sx={{gap: 1.5}}>
        <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Template name')} value={draft.name} disabled={!editable} onChange={(event) => set({name: event.target.value})} />
          <div aria-label={gettext('Status')}><strong>{STATUS_WORDS[record.status]}</strong>{` · ${gettext('version')} ${record.version} · ${gettext('revision')} ${record.revision}`}</div>
          <Button intent="primary" onClick={save} disabled={!editable || !dirty || busy}>{gettext('Save')}</Button>
          {actions.map((a) => <Button key={a.to} onClick={() => move(a.to)} disabled={busy || dirty} aria-label={a.label}>{a.label}</Button>)}
          <Button onClick={() => setCopyName(`${draft.name} ${gettext('(copy)')}`)} disabled={!record.can_edit}>{gettext('Duplicate')}</Button>
          <a href={client.exportUrl(templateId)} download>{gettext('Export file')}</a>
          <Button onClick={() => (confirmDelete ? remove() : setConfirmDelete(true))} disabled={!record.can_edit || ['APPROVED', 'PENDING'].includes(record.status) || busy}>
            {confirmDelete ? gettext('Confirm: delete this template') : gettext('Delete')}</Button>
        </Box>
        {dirty && actions.length ? <div style={{opacity: 0.8}}>{gettext('Save your changes before changing the status.')}</div> : null}
        {record.status === 'APPROVED' && record.can_edit ? <div role="status">{gettext('This version is approved. Editing starts the next version as work in progress; the approved one stays as it is.')}</div> : null}
        {record.status === 'PENDING' ? <div role="status">{gettext('This template is awaiting approval and is not edited. An approver can approve it or send it back.')}</div> : null}
        {!record.can_edit ? <div role="status">{gettext('You can read this template. Designing needs the permission to design report templates.')}</div> : null}
        {copyName !== null ? (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <TextField label={gettext('Name of the copy')} value={copyName} onChange={(event) => setCopyName(event.target.value)} />
            <Button intent="primary" onClick={duplicate} disabled={busy || !copyName.trim()}>{gettext('Make the copy')}</Button>
            <Button onClick={() => setCopyName(null)}>{gettext('Cancel')}</Button>
          </Box>) : null}
        {message ? <div role={message.kind === 'error' ? 'alert' : 'status'}>{message.text}</div> : null}
        <Box role="tablist" aria-label={gettext('Designer')} sx={{display: 'flex', gap: 1}}>
          {tabs().map(([id, label]) => <Button key={id} role="tab" aria-selected={tab === id} intent={tab === id ? 'primary' : 'neutral'} onClick={() => setTab(id)}>{label}</Button>)}
        </Box>
        {tab === 'blocks' ? (
          <>
            <BlockList blocks={draft.blocks} path={[]} template={draft} catalog={catalog} inRepeat={false} editable={editable} onTree={onTree}
              selectedId={where?.id} onSelect={(id) => reportSelection.set({blockId: id})} />
            {editable ? (
              <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
                <Select label={gettext('Add a block')} value={adding} placeholder={gettext('Choose a kind of block')}
                  options={Object.entries(BLOCK_LABELS).map(([value, label]) => ({value, label}))} onChange={setAdding} />
                <Button aria-label={gettext('Add the block')} disabled={!adding} onClick={() => {
                  setDraft((t) => {
                    const samples = adding === 'table' && !Object.keys(t.samples).length ? {...t.samples, sample_data: newSample()} : t.samples;
                    return {...t, samples, blocks: addBlock(t.blocks, null, newBlock(adding, {samples}))};
                  });
                  setAdding('');
                }}>{gettext('Add')}</Button>
              </Box>) : null}
          </>) : null}
        {tab === 'parameters' ? <ParametersTab template={draft} editable={editable} set={set} /> : null}
        {tab === 'page' ? <PageTab template={draft} catalog={catalog} editable={editable} set={set} /> : null}
        {tab === 'samples' ? <SamplesTab client={client} template={draft} editable={editable} set={set} setTemplate={setDraft} /> : null}
        {tab === 'preview' ? <PreviewTab client={client} template={draft} record={record} /> : null}
      </Stack>
    </Box>
  );
}

TemplateDesigner.propTypes = {client: PropTypes.object.isRequired, templateId: PropTypes.string.isRequired, catalog: PropTypes.object, onChanged: PropTypes.func,
  onOpen: PropTypes.func, onClose: PropTypes.func};
