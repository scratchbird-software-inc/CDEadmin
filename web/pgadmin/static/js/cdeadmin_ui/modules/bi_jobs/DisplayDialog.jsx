/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * A display: a datasource of the job drawn as a table, chart or KPI by the shared DDN viewer (docs/ANALYTICS_JOB_MODEL.md). This is
 * the first slice (one datasource, chart type and column mapping); the Metabase and Superset option families are added to the
 * same display as typed properties.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {MultiSelect} from '../../primitives/AdvancedControls';
import {canRedo, canUndo, history, record, redo, undo} from './dashboardLayout';
import {AGGREGATE_FUNCTIONS, CHART_TYPES, CLICK_MODES, CURRENCIES, DATE_GRAIN_CHOICES, EXPORT_FORMATS, currencyOfPrefix, RULE_OPERATORS, SORT_CHOICES, STACK_CHOICES, displayFromState, newRule, ruleColumns, ruleNeeds, stateFromDisplay} from './jobModel';

export function DisplayDialog({open, job, display, onSave, onClose, busy = false, error = '', draft = false}) {
  const datasources = job?.datasources || [];
  // Undo and redo (AN-Q-16): every change is a step; a change after an undo drops what was undone.
  const [h, setH] = useState(() => history(stateFromDisplay(null)));
  const s = h.present;
  const set = (key, value) => setH((cur) => record(cur, {...cur.present, [key]: value}));

  useEffect(() => {
    if (open) setH(history(stateFromDisplay(display, datasources[0]?.name || '')));
  }, [open, display]); // eslint-disable-line react-hooks/exhaustive-deps

  const columns = useMemo(() => {
    const ds = datasources.find((d) => d.name === s.datasource);
    return (ds?.columns || []).map((c) => ({value: c.name, label: c.name}));
  }, [datasources, s.datasource]);
  const withBlank = (list) => [{value: '', label: gettext('(automatic)')}, ...list];
  const isTable = s.chartType === 'table' || s.chartType === 'pivot';
  const hasAxes = ['bar', 'row', 'line', 'area', 'combo', 'waterfall', 'pareto', 'scatter', 'bubble'].includes(s.chartType);

  return (
    <Dialog open={open} title={draft ? `${gettext('Draft from AI, review before saving')}: ${display?.name || ''}` : display ? `${gettext('Display')}: ${display.name}` : gettext('New display')} size="medium" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={!canUndo(h)} aria-label={gettext('Undo')} onClick={() => setH(undo)}>{gettext('Undo')}</Button>
          <Button disabled={!canRedo(h)} aria-label={gettext('Redo')} onClick={() => setH(redo)}>{gettext('Redo')}</Button>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!s.name.trim() || !s.datasource} onClick={() => onSave(displayFromState(s))}>
            {gettext('Save display')}
          </Button>
        </>
      )}>
      <Stack gap="standard">
        <TextField autoFocus required label={gettext('Name')} value={s.name} onChange={(e) => set('name', e.target.value)} />
        <TextField label={gettext('Title')} value={s.title} onChange={(e) => set('title', e.target.value)}
          helperText={gettext('Shown above the display. Leave empty to use the name.')} />
        <Select label={gettext('Datasource')} value={s.datasource} onChange={(v) => { set('datasource', v); set('x', ''); set('y', ''); }}
          options={datasources.map((d) => ({value: d.name, label: `${d.name} (${d.mode})`}))}
          helperText={datasources.length ? '' : gettext('Add a datasource to the job first.')} />
        <Select label={gettext('Display as')} value={s.chartType} onChange={(v) => set('chartType', v)} options={CHART_TYPES} />
        <Box sx={{fontWeight: 600}}>{gettext('Options')}</Box>
        <Box sx={{display: 'flex', gap: 1}}>
          <Select label={gettext('Sort')} value={s.sort} onChange={(v) => set('sort', v)} options={SORT_CHOICES} />
          <TextField label={gettext('Only the first')} type="number" value={String(s.topN)} onChange={(e) => set('topN', e.target.value)} helperText={gettext('Empty shows them all')} />
          <TextField label={gettext('Colour')} value={s.color} placeholder="#2563eb" onChange={(e) => set('color', e.target.value)} helperText={gettext('Empty uses the palette')} />
        </Box>
        {hasAxes && s.seriesBy && s.chartType === 'bar' && (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <Select label={gettext('Series are')} value={s.stack} onChange={(v) => set('stack', v)} options={STACK_CHOICES} />
            <Checkbox label={gettext('Show the legend')} checked={s.legend} onChange={(on) => set('legend', on)} />
          </Box>
        )}
        {hasAxes && (
          <Box sx={{display: 'flex', gap: 1}}>
            <TextField label={gettext('Title under the chart')} value={s.xTitle} inputProps={{maxLength: 80}} onChange={(e) => set('xTitle', e.target.value)} />
            <TextField label={gettext('Title beside the chart')} value={s.yTitle} inputProps={{maxLength: 80}} onChange={(e) => set('yTitle', e.target.value)} />
          </Box>
        )}
        {hasAxes && (
          <Box sx={{display: 'flex', gap: 1}}>
            <TextField label={gettext('Lowest value shown')} type="number" value={String(s.yMin)} onChange={(e) => set('yMin', e.target.value)} helperText={gettext('Empty starts at 0')} />
            <TextField label={gettext('Highest value shown')} type="number" value={String(s.yMax)} onChange={(e) => set('yMax', e.target.value)} helperText={gettext('Empty fits the data')} />
            <TextField label={gettext('Goal line at')} type="number" value={String(s.goalValue)} onChange={(e) => set('goalValue', e.target.value)} />
            <TextField label={gettext('Goal label')} value={s.goalLabel} inputProps={{maxLength: 80}} onChange={(e) => set('goalLabel', e.target.value)} />
          </Box>
        )}
        {/* Six number-format fields in one row left "Group dates by" three lines tall; let them wrap. */}
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap', '& > *': {flex: '1 1 150px', minWidth: 140}}}>
          <Select label={gettext('Currency')} value={currencyOfPrefix(s.prefix)}
            onChange={(code) => { const c = CURRENCIES.find((x) => x.code === code); if (c) { set('prefix', c.symbol); set('decimals', c.decimals); } else set('prefix', ''); }}
            options={[{value: '', label: gettext('(none)')}, ...CURRENCIES.map((c) => ({value: c.code, label: `${c.code} ${c.symbol.trim()}`}))]}
            helperText={gettext('Sets the symbol and the decimals; change them below if you need to')} />
          <Select label={gettext('Group dates by')} value={s.dateGrain} onChange={(v) => set('dateGrain', v)} options={DATE_GRAIN_CHOICES} />
          <TextField label={gettext('Decimals')} type="number" value={String(s.decimals)} onChange={(e) => set('decimals', e.target.value)} helperText={gettext('Empty chooses')} />
          <TextField label={gettext('Before the number')} value={s.prefix} onChange={(e) => set('prefix', e.target.value)} />
          <TextField label={gettext('After the number')} value={s.suffix} onChange={(e) => set('suffix', e.target.value)} />
        </Box>
        <Box sx={{display: 'flex', gap: 2}}>
          <Checkbox label={gettext('Short form (1.5k, 2M)')} checked={s.compact} onChange={(on) => set('compact', on)} />
          <Checkbox label={gettext('As a percent')} checked={s.percent} onChange={(on) => set('percent', on)} />
          <Checkbox label={gettext('Show the values on the chart')} checked={s.showValues} onChange={(on) => set('showValues', on)} />
        </Box>
        {isTable && (
          <Box>
            <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('Conditional formatting')}</Box>
            {s.rules.length === 0 && <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>{gettext('No rule yet. The first rule that applies to a cell colours it.')}</Box>}
            {s.rules.map((r, i) => {
              const needs = ruleNeeds(r.operator);
              const setRule = (patch) => set('rules', s.rules.map((x, k) => (k === i ? {...x, ...patch} : x)));
              const names = ruleColumns(s, datasources.find((d) => d.name === s.datasource));
              return (
                <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap', mb: 0.5}}>
                  <Select label={gettext('Column')} value={r.column} onChange={(v) => setRule({column: v})} options={[...(names.includes(r.column) || !r.column ? [] : [{value: r.column, label: r.column}]), ...names.map((n) => ({value: n, label: n}))]} />
                  <Select label={gettext('When it')} value={r.operator} onChange={(v) => setRule({operator: v})} options={RULE_OPERATORS} />
                  {needs.value && <TextField label={needs.value2 ? gettext('From') : gettext('Value')} value={r.value} onChange={(e) => setRule({value: e.target.value})} />}
                  {needs.value2 && <TextField label={gettext('To')} value={r.value2} onChange={(e) => setRule({value2: e.target.value})} />}
                  <TextField label={gettext('Colour')} value={r.color} placeholder="#fde68a" onChange={(e) => setRule({color: e.target.value})} />
                  <Checkbox label={gettext('Whole row')} checked={r.row} onChange={(on) => setRule({row: on})} />
                  <Button onClick={() => set('rules', s.rules.filter((_, k) => k !== i))}>{gettext('Remove')}</Button>
                </Box>
              );
            })}
            <Button disabled={s.rules.length >= 20} onClick={() => set('rules', [...s.rules, newRule()])}>{gettext('Add rule')}</Button>
          </Box>
        )}
        <Box sx={{fontWeight: 600}}>{gettext('Result policy')}</Box>
        <MultiSelect label={gettext('Columns nobody may see or export')} size="small" options={columns}
          value={columns.filter((c) => s.redact.includes(c.value))} isOptionEqualToValue={(a, b) => a.value === b.value}
          onChange={(next) => set('redact', next.map((x) => x.value))}
          helperText={gettext('A redacted column is removed before anything is drawn, paged or exported; a filter on it is ignored.')} />
        <Checkbox label={gettext('Allow readers to export the result')} checked={s.exportAllowed} onChange={(on) => set('exportAllowed', on)} />
        {s.exportAllowed && (
          <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap'}} role="group" aria-label={gettext('Export formats')}>
            {EXPORT_FORMATS.map((f) => (
              <Checkbox key={f} label={f} checked={s.exportFormats.includes(f)}
                onChange={(on) => set('exportFormats', on ? [...s.exportFormats, f] : s.exportFormats.filter((x) => x !== f))} />
            ))}
          </Box>
        )}
        <Box sx={{display: 'flex', gap: 1}}>
          <TextField label={gettext('Reuse a result for (seconds)')} type="number" value={String(s.cacheTtl)} onChange={(e) => set('cacheTtl', e.target.value)} helperText={gettext('0 to 86400; 300 by default')} />
          <TextField label={gettext('Rows per page')} type="number" value={String(s.pageSize)} onChange={(e) => set('pageSize', e.target.value)} helperText={gettext('1 to 500; 100 by default')} />
        </Box>
        <Select label={gettext('When a mark is clicked on a dashboard')} value={s.click || 'cross_filter'} onChange={(v) => set('click', v)} options={CLICK_MODES} />
        <Box sx={{display: 'flex', gap: 1}}>
          <Select label={gettext('Summarise with')} value={s.aggFunction}
            onChange={(v) => { set('aggFunction', v); set('x', ''); set('y', ''); if (!v) { set('groupBy', ''); set('seriesBy', ''); set('aggValue', ''); } }}
            options={[{value: '', label: gettext('(rows as they are)')}, ...AGGREGATE_FUNCTIONS]} />
          {s.aggFunction && s.aggFunction !== 'count' && <Select label={gettext('Of column')} value={s.aggValue} onChange={(v) => set('aggValue', v)} options={withBlank(columns)} />}
          {s.aggFunction && <Select label={gettext('Per group of')} value={s.groupBy} onChange={(v) => { set('groupBy', v); if (!v) set('seriesBy', ''); }} options={[{value: '', label: gettext('(one value for all rows)')}, ...columns]} />}
          {s.aggFunction && s.groupBy && !isTable && ['bar', 'line', 'area'].includes(s.chartType) && <Select label={gettext('Split into series by')} value={s.seriesBy} onChange={(v) => set('seriesBy', v)} options={[{value: '', label: gettext('(no split)')}, ...columns.filter((c) => (c.value ?? c) !== s.groupBy)]} />}
        </Box>
        {!isTable && !s.aggFunction && (
          <Box sx={{display: 'flex', gap: 1}}>
            <Select label={gettext('X (category or time)')} value={s.x} onChange={(v) => set('x', v)} options={withBlank(columns)} />
            <Select label={gettext('Y (measure)')} value={s.y} onChange={(v) => set('y', v)} options={withBlank(columns)} />
            {s.chartType === 'bubble' && <Select label={gettext('Size of the bubble')} value={s.size} onChange={(v) => set('size', v)} options={withBlank(columns)} />}
            {s.chartType === 'heatmap' && <Select label={gettext('Rows of the grid (series)')} value={s.series} onChange={(v) => set('series', v)} options={withBlank(columns)} />}
          </Box>
        )}
      </Stack>
    </Dialog>
  );
}

DisplayDialog.propTypes = {
  open: PropTypes.bool,
  job: PropTypes.object,
  display: PropTypes.object,
  onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool,
  error: PropTypes.string,
};
