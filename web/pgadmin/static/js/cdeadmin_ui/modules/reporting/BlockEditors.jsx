/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// One typed form per kind of block (docs/REPORTING.md RP-TPL-01, 06 to 10, RP-D23, RP-D24, RP-D30). A block is filled in with controls: nothing is
// typed as code, a field is picked, a condition is one of three forms. The host checks the whole template when it is saved or previewed.

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import SegmentsEditor from './SegmentsEditor';
import {CONDITION_WORDS, OPERATOR_WORDS, parseSource, sourceColumns, sourceLabel, sourceOptions, sourceValue} from './templateModel';

const num = (event, fallback) => (event.target.value === '' ? fallback : Number(event.target.value));
const opts = (words) => Object.entries(words).map(([value, label]) => ({value, label}));

function SourcePicker({label, template, catalog, value, onChange}) {
  const options = sourceOptions(template, catalog);
  const current = sourceValue(value);
  if (current && !options.some((o) => o.value === current)) options.push({value: current, label: sourceLabel(value)});         // a source the picker does not offer (an Analytics display, another server) is kept as it is
  return <Select label={label} value={current} options={options} onChange={(v) => onChange(parseSource(v))} />;
}
SourcePicker.propTypes = {label: PropTypes.string.isRequired, template: PropTypes.object.isRequired, catalog: PropTypes.object, value: PropTypes.object, onChange: PropTypes.func.isRequired};

function ColumnPicker({label, columns, value, onChange, allowNone}) {
  const options = [...(allowNone ? [{value: '', label: gettext('None')}] : []), ...columns.map((c) => ({value: c, label: c}))];
  return <Select label={label} value={value || ''} options={options} onChange={(v) => onChange(v || null)} />;
}
ColumnPicker.propTypes = {label: PropTypes.string.isRequired, columns: PropTypes.array.isRequired, value: PropTypes.string, onChange: PropTypes.func.isRequired, allowNone: PropTypes.bool};

function TableForm({block, template, catalog, patch}) {
  const available = sourceColumns(block.source, template, catalog);
  const setColumn = (i, change) => patch({columns: block.columns.map((c, j) => (j === i ? {...c, ...change} : c))});
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
      <SourcePicker label={gettext('Data from')} template={template} catalog={catalog} value={block.source} onChange={(source) => patch({source})} />
      <Box>
        <Button aria-label={gettext('Use every column of the source')} onClick={() => patch({columns: available.map((name) => ({field: name, label: name, format: 'text', align: 'left'}))})}
          disabled={available.length === 0}>{gettext('Use every column of the source')}</Button>
      </Box>
      <table aria-label={gettext('Table columns')} style={{borderCollapse: 'collapse'}}>
        <thead><tr><th scope="col">{gettext('Column')}</th><th scope="col">{gettext('Heading')}</th><th scope="col">{gettext('Format')}</th><th scope="col">{gettext('Align')}</th><th scope="col">{gettext('Total')}</th><th scope="col" /></tr></thead>
        <tbody>
          {block.columns.map((c, i) => (
            <tr key={i}>
              <td>
                {available.length ? (
                  <Select aria-label={`${gettext('Source column')} ${i + 1}`} value={c.field} options={available.map((a) => ({value: a, label: a}))}
                    onChange={(field) => setColumn(i, {field, label: c.label === c.field ? field : c.label})} />
                ) : <input aria-label={`${gettext('Source column')} ${i + 1}`} value={c.field} onChange={(event) => setColumn(i, {field: event.target.value})} />}
              </td>
              <td><input aria-label={`${gettext('Heading of column')} ${i + 1}`} value={c.label} onChange={(event) => setColumn(i, {label: event.target.value})} /></td>
              <td><Select aria-label={`${gettext('Format of column')} ${i + 1}`} value={c.format} options={(catalog?.formats || ['text', 'number', 'date', 'percent']).map((f) => ({value: f, label: f}))}
                onChange={(format) => setColumn(i, {format})} /></td>
              <td><Select aria-label={`${gettext('Alignment of column')} ${i + 1}`} value={c.align} options={['left', 'right', 'centre'].map((a) => ({value: a, label: a}))} onChange={(align) => setColumn(i, {align})} /></td>
              <td><input type="checkbox" aria-label={`${gettext('Total column')} ${i + 1}`} checked={block.totals.includes(c.field)}
                onChange={(event) => patch({totals: event.target.checked ? [...block.totals, c.field] : block.totals.filter((t) => t !== c.field)})} /></td>
              <td><Button aria-label={`${gettext('Remove column')} ${i + 1}`} disabled={block.columns.length === 1}
                onClick={() => patch({columns: block.columns.filter((_, j) => j !== i), totals: block.totals.filter((t) => t !== c.field)})}>{gettext('Remove')}</Button></td>
            </tr>))}
        </tbody>
      </table>
      <Box><Button onClick={() => patch({columns: [...block.columns, {field: available[0] || '', label: available[0] || '', format: 'text', align: 'left'}]})}>{gettext('Add column')}</Button></Box>
      <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <ColumnPicker label={gettext('Sort by')} allowNone columns={block.columns.map((c) => c.field)} value={block.sort[0]?.field}
          onChange={(field) => patch({sort: field ? [{field, descending: block.sort[0]?.descending || false}] : []})} />
        <label><input type="checkbox" aria-label={gettext('Sort largest first')} checked={Boolean(block.sort[0]?.descending)} disabled={!block.sort.length}
          onChange={(event) => patch({sort: [{...block.sort[0], descending: event.target.checked}]})} /> {gettext('largest first')}</label>
        <ColumnPicker label={gettext('Group by')} allowNone columns={block.columns.map((c) => c.field)} value={block.group_by} onChange={(group_by) => patch({group_by})} />
        <TextField label={gettext('Caption')} value={block.caption} onChange={(event) => patch({caption: event.target.value})} />
        <TextField label={gettext('Most rows')} value={String(block.max_rows)} onChange={(event) => patch({max_rows: num(event, 200)})} />
      </Box>
    </Box>
  );
}
TableForm.propTypes = {block: PropTypes.object.isRequired, template: PropTypes.object.isRequired, catalog: PropTypes.object, patch: PropTypes.func.isRequired};

function ConditionForm({block, template, catalog, patch}) {
  const cond = block.condition;
  const setCond = (change) => patch({condition: {...cond, ...change}});
  const fresh = (kind) => {
    const source = cond.source || {kind: 'sample', name: Object.keys(template.samples)[0] || 'sample_data'};
    if (kind === 'rows_exist') return {kind, source, negate: cond.negate};
    if (kind === 'compare') return {kind, source, field: '', op: 'equals', value: '', negate: cond.negate};
    return {kind, param: template.parameters[0]?.key || '', value: '', negate: cond.negate};
  };
  return (
    <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
      <Select label={gettext('Show these blocks when')} value={cond.kind} options={opts(CONDITION_WORDS)} onChange={(kind) => patch({condition: fresh(kind)})} />
      {cond.kind !== 'parameter_equals' ? <SourcePicker label={gettext('Source')} template={template} catalog={catalog} value={cond.source} onChange={(source) => setCond({source})} /> : null}
      {cond.kind === 'compare' ? (
        <>
          <ColumnPicker label={gettext('Column')} columns={sourceColumns(cond.source, template, catalog)} value={cond.field} onChange={(field) => setCond({field: field || ''})} />
          <Select label={gettext('Compared')} value={cond.op} options={opts(OPERATOR_WORDS)} onChange={(op) => setCond({op})} />
          <TextField label={gettext('Value')} value={cond.value} onChange={(event) => setCond({value: event.target.value})} />
        </>) : null}
      {cond.kind === 'parameter_equals' ? (
        <>
          <Select label={gettext('Parameter')} value={cond.param} options={template.parameters.map((p) => ({value: p.key, label: p.label}))} onChange={(param) => setCond({param})} />
          <TextField label={gettext('Equals')} value={cond.value} onChange={(event) => setCond({value: event.target.value})} />
        </>) : null}
      <label><input type="checkbox" aria-label={gettext('Show when it is not so')} checked={Boolean(cond.negate)} onChange={(event) => setCond({negate: event.target.checked})} /> {gettext('the other way round')}</label>
    </Box>
  );
}
ConditionForm.propTypes = {block: PropTypes.object.isRequired, template: PropTypes.object.isRequired, catalog: PropTypes.object, patch: PropTypes.func.isRequired};

export default function BlockForm({block, template, catalog, inRepeat, patch}) {
  const t = block.type;
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
      {t === 'heading' ? (
        <>
          <Select label={gettext('Level')} value={String(block.level)} options={[1, 2, 3, 4].map((n) => ({value: String(n), label: `${gettext('Level')} ${n}`}))} onChange={(v) => patch({level: Number(v)})} />
          <SegmentsEditor label={gettext('Heading text')} template={template} inRepeat={inRepeat} value={block.text} onChange={(text) => patch({text})} />
        </>) : null}
      {t === 'text' ? <SegmentsEditor label={gettext('Text')} template={template} inRepeat={inRepeat} value={block.content} onChange={(content) => patch({content})} /> : null}
      {t === 'table' ? <TableForm block={block} template={template} catalog={catalog} patch={patch} /> : null}
      {t === 'chart' ? (
        <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap'}}>
          <TextField label={gettext('Analytics job')} value={block.display.job_id} onChange={(event) => patch({display: {...block.display, job_id: event.target.value}})} />
          <TextField label={gettext('Display')} value={block.display.display} onChange={(event) => patch({display: {...block.display, display: event.target.value}})} />
          <TextField label={gettext('Width (% of the page)')} value={String(block.width)} onChange={(event) => patch({width: num(event, 100)})} />
          <TextField label={gettext('Alternative text (required)')} value={block.alt} onChange={(event) => patch({alt: event.target.value})} />
          <TextField label={gettext('Caption')} value={block.caption} onChange={(event) => patch({caption: event.target.value})} />
        </Box>) : null}
      {t === 'image' ? (
        <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'flex-end'}}>
          <label>{gettext('Picture (PNG or JPEG, up to 256 KB)')}{' '}
            <input type="file" accept="image/png,image/jpeg" aria-label={gettext('Choose a picture')} onChange={async (event) => {
              const file = event.target.files?.[0];
              if (!file) return;
              const buffer = new Uint8Array(await file.arrayBuffer());
              let binary = '';
              buffer.forEach((b) => { binary += String.fromCharCode(b); });
              patch({data: window.btoa(binary), media_type: file.type === 'image/jpeg' ? 'image/jpeg' : 'image/png'});
            }} /></label>
          <span>{block.data ? gettext('A picture is attached.') : gettext('No picture yet.')}</span>
          <TextField label={gettext('Alternative text (required)')} value={block.alt} onChange={(event) => patch({alt: event.target.value})} />
          <TextField label={gettext('Caption')} value={block.caption} onChange={(event) => patch({caption: event.target.value})} />
        </Box>) : null}
      {t === 'toc' ? <TextField label={gettext('Down to heading level')} value={String(block.max_level)} onChange={(event) => patch({max_level: num(event, 3)})} /> : null}
      {t === 'sign_off' ? (
        <Box sx={{display: 'flex', flexDirection: 'column', gap: 0.5}} role="group" aria-label={gettext('Approvers')}>
          {block.approvers.map((a, i) => (
            <Box key={i} sx={{display: 'flex', gap: 1}}>
              <input aria-label={`${gettext('Approver')} ${i + 1} ${gettext('name')}`} placeholder={gettext('Name')} value={a.name}
                onChange={(event) => patch({approvers: block.approvers.map((x, j) => (j === i ? {...x, name: event.target.value} : x))})} />
              <input aria-label={`${gettext('Approver')} ${i + 1} ${gettext('role')}`} placeholder={gettext('Role')} value={a.role}
                onChange={(event) => patch({approvers: block.approvers.map((x, j) => (j === i ? {...x, role: event.target.value} : x))})} />
              <Button aria-label={`${gettext('Remove approver')} ${i + 1}`} disabled={block.approvers.length === 1} onClick={() => patch({approvers: block.approvers.filter((_, j) => j !== i)})}>{gettext('Remove')}</Button>
            </Box>))}
          <Box><Button onClick={() => patch({approvers: [...block.approvers, {name: '', role: ''}]})}>{gettext('Add approver')}</Button></Box>
        </Box>) : null}
      {t === 'prompt' ? (
        <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'flex-end'}}>
          <TextField label={gettext('Label')} value={block.label} onChange={(event) => patch({label: event.target.value})} />
          <TextField label={gettext('Guidance')} value={block.guidance} onChange={(event) => patch({guidance: event.target.value})} />
          <label><input type="checkbox" aria-label={gettext('Needed to send')} checked={Boolean(block.needed_to_send)} onChange={(event) => patch({needed_to_send: event.target.checked})} /> {gettext('needed before the report can be sent')}</label>
        </Box>) : null}
      {t === 'conditional' ? <ConditionForm block={block} template={template} catalog={catalog} patch={patch} /> : null}
      {t === 'repeat' ? (
        <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap'}}>
          <SourcePicker label={gettext('Source')} template={template} catalog={catalog} value={block.source} onChange={(source) => patch({source})} />
          <ColumnPicker label={gettext('One section for each value of')} columns={sourceColumns(block.source, template, catalog)} value={block.group_by} onChange={(group_by) => patch({group_by: group_by || ''})} />
        </Box>) : null}
      <label><input type="checkbox" aria-label={gettext('Sensitive')} checked={Boolean(block.sensitive)} onChange={(event) => patch({sensitive: event.target.checked})} /> {gettext('sensitive: left out of the report unless the sender includes it')}</label>
    </Box>
  );
}

BlockForm.propTypes = {block: PropTypes.object.isRequired, template: PropTypes.object.isRequired, catalog: PropTypes.object, inRepeat: PropTypes.bool, patch: PropTypes.func.isRequired};
