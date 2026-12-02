/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * A display: a datasource of the job drawn as a table, chart or KPI by the shared DDN viewer (docs/BI_JOB_MODEL.md). This is
 * the first slice (one datasource, chart type and column mapping); the Metabase and Superset option families are added to the
 * same display as typed properties.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack, Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {AGGREGATE_FUNCTIONS, CHART_TYPES, CLICK_MODES, SORT_CHOICES, displayFromState, stateFromDisplay} from './jobModel';

export function DisplayDialog({open, job, display, onSave, onClose, busy = false, error = ''}) {
  const datasources = job?.datasources || [];
  const [s, setS] = useState(() => stateFromDisplay(null));
  const set = (key, value) => setS((cur) => ({...cur, [key]: value}));

  useEffect(() => {
    if (open) setS(stateFromDisplay(display, datasources[0]?.name || ''));
  }, [open, display]); // eslint-disable-line react-hooks/exhaustive-deps

  const columns = useMemo(() => {
    const ds = datasources.find((d) => d.name === s.datasource);
    return (ds?.columns || []).map((c) => ({value: c.name, label: c.name}));
  }, [datasources, s.datasource]);
  const withBlank = (list) => [{value: '', label: gettext('(automatic)')}, ...list];
  const isTable = s.chartType === 'table' || s.chartType === 'pivot';

  return (
    <Dialog open={open} title={display ? `${gettext('Display')}: ${display.name}` : gettext('New display')} size="medium" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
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
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
          <TextField label={gettext('Decimals')} type="number" value={String(s.decimals)} onChange={(e) => set('decimals', e.target.value)} helperText={gettext('Empty chooses')} />
          <TextField label={gettext('Before the number')} value={s.prefix} onChange={(e) => set('prefix', e.target.value)} />
          <TextField label={gettext('After the number')} value={s.suffix} onChange={(e) => set('suffix', e.target.value)} />
        </Box>
        <Box sx={{display: 'flex', gap: 2}}>
          <Checkbox label={gettext('Short form (1.5k, 2M)')} checked={s.compact} onChange={(on) => set('compact', on)} />
          <Checkbox label={gettext('As a percent')} checked={s.percent} onChange={(on) => set('percent', on)} />
          <Checkbox label={gettext('Show the values on the chart')} checked={s.showValues} onChange={(on) => set('showValues', on)} />
        </Box>
        <Select label={gettext('When a mark is clicked on a dashboard')} value={s.click || 'cross_filter'} onChange={(v) => set('click', v)} options={CLICK_MODES} />
        <Box sx={{display: 'flex', gap: 1}}>
          <Select label={gettext('Summarise with')} value={s.aggFunction}
            onChange={(v) => { set('aggFunction', v); set('x', ''); set('y', ''); if (!v) { set('groupBy', ''); set('aggValue', ''); } }}
            options={[{value: '', label: gettext('(rows as they are)')}, ...AGGREGATE_FUNCTIONS]} />
          {s.aggFunction && s.aggFunction !== 'count' && <Select label={gettext('Of column')} value={s.aggValue} onChange={(v) => set('aggValue', v)} options={withBlank(columns)} />}
          {s.aggFunction && <Select label={gettext('Per group of')} value={s.groupBy} onChange={(v) => set('groupBy', v)} options={[{value: '', label: gettext('(one value for all rows)')}, ...columns]} />}
        </Box>
        {!isTable && !s.aggFunction && (
          <Box sx={{display: 'flex', gap: 1}}>
            <Select label={gettext('X (category or time)')} value={s.x} onChange={(v) => set('x', v)} options={withBlank(columns)} />
            <Select label={gettext('Y (measure)')} value={s.y} onChange={(v) => set('y', v)} options={withBlank(columns)} />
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
