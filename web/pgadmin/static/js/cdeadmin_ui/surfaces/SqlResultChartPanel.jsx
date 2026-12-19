/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Graph view of the active result (data_navigator_surfaces.rst GRV-01 to GRV-04): the host writes the DDN chart, the shared DDN viewer draws it. */

import PropTypes from 'prop-types';
import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import gettext from 'sources/gettext';
import {Box, Stack} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {Checkbox, Select} from '../primitives/Choice';
import {Banner} from '../feedback/Indicators';
import {DDNViewerSurface} from '../integrations/ddn/DDNViewerSurface';
import {chartRequest, chartTypes, reconcileChoices, xAxisOptions, yAxisOptions} from './resultChart';

function downloadSvg(svg) {
  const url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = `graph_visualiser-${Date.now()}.svg`;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * `columns` and `rows` are the active result's; `resultKey` changes when another
 * result or statement replaces it; `callHost(action, body)` runs a SQL surface action.
 */
export default function SqlResultChartPanel({columns, rows, resultKey, callHost, disabled = false}) {
  const [choices, setChoices] = useState({type: 'line', x: '', y: []});
  const [open, setOpen] = useState(true);
  const [chart, setChart] = useState(null);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const first = useRef(true);

  // A new result clears the picture and keeps the choices that still name a column.
  useEffect(() => {
    if(first.current) {
      first.current = false;
      return;
    }
    setChart(null);
    setProblem('');
    setChoices((current) => reconcileChoices(current, columns, rows));
  }, [resultKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const xOptions = useMemo(() => xAxisOptions(columns), [columns]);
  const yOptions = useMemo(() => yAxisOptions(columns, rows), [columns, rows]);
  const request = chartRequest(choices);
  const isPie = choices.type === 'pie';

  const generate = useCallback(async () => {
    if(!request) return;
    setBusy(true);
    setProblem('');
    try {
      setChart(await callHost('result_chart', request));
    } catch(error) {
      setChart(null);
      setProblem(error?.message || String(error));
    } finally {
      setBusy(false);
    }
  }, [callHost, request]);

  const toggleY = (name, checked) => setChoices((current) => ({
    ...current,
    y: isPie ? (checked ? [name] : []) : (checked ? [...current.y, name] : current.y.filter((item) => item !== name)),
  }));

  return <Box data-cdeadmin-qa-key="sql-surface-3b-graph" sx={{p: 1.5, display: 'grid', gap: 1}}>
    <Stack direction="row" gap="standard" style={{alignItems: 'end', justifyContent: 'space-between'}}>
      <Select label={gettext('Graph Type')} value={choices.type} options={chartTypes()}
        onChange={(type) => setChoices((current) => ({...current, type, y: type === 'pie' ? current.y.slice(0, 1) : current.y}))} />
      <Stack direction="row" gap="compact">
        <Button intent="primary" disabled={disabled || busy || !request} onClick={generate}>
          {gettext('Generate')}
        </Button>
        <Button onClick={() => setOpen((value) => !value)} aria-expanded={open}>
          {open ? gettext('Collapse') : gettext('Expand')}
        </Button>
      </Stack>
    </Stack>
    {open && <>
      <Select label={isPie ? gettext('Label') : gettext('X Axis')} value={choices.x} options={xOptions}
        placeholder={gettext('Choose a column')} onChange={(x) => setChoices((current) => ({...current, x}))} />
      <fieldset style={{border: 0, padding: 0, margin: 0}} data-cdeadmin-qa-key="graph-y-axis">
        <legend style={{fontSize: '0.8rem', marginBottom: 4}}>{isPie ? gettext('Value') : gettext('Y Axis')}</legend>
        {yOptions.length === 0
          ? <div style={{fontSize: '0.78rem', opacity: 0.75}}>{gettext('This result has no numeric column to plot.')}</div>
          : yOptions.map((option) => <Checkbox key={option.value} label={option.label}
            checked={choices.y.includes(option.value)} onChange={(checked) => toggleY(option.value, checked)} />)}
      </fieldset>
    </>}
    {problem && <Banner status="error">{problem}</Banner>}
    {chart && <>
      <div style={{fontSize: '0.74rem', opacity: 0.75}} data-cdeadmin-qa-key="graph-row-count">
        {chart.truncated
          ? gettext('Drawing %s of %s rows. A chart draws at most %s rows.', chart.rows_drawn, chart.rows_in_view, chart.rows_drawn)
          : gettext('Drawing %s rows.', chart.rows_drawn)}
      </div>
      <Box style={{height: 360, overflow: 'auto'}}>
        <DDNViewerSurface files={chart.files} entry={chart.viewer_entry || chart.entry} view={chart.viewer_view === undefined ? chart.view : chart.viewer_view}
          showViewSelector={false} onExport={(svg) => downloadSvg(svg)} />
      </Box>
    </>}
  </Box>;
}

SqlResultChartPanel.propTypes = {
  columns: PropTypes.array,
  rows: PropTypes.array,
  resultKey: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
  callHost: PropTypes.func.isRequired,
  disabled: PropTypes.bool,
};
