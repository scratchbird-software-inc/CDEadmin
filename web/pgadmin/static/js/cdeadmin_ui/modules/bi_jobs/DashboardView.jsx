/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * A dashboard as it is viewed (docs/ANALYTICS_MODULE.md AN-DASH-02 to 09; mockup 29): tabs, the 24-column grid of cards, filter controls by kind
 * (one value, several values, a search box, a range), the author's default and pinned values, cross filters, links, automatic refresh, a full
 * screen and a presentation mode without controls. The cards are drawn by the shared viewer; text is markdown through React elements; a metric
 * panel is labelled as the snapshot it is.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {MultiSelect} from '../../primitives/AdvancedControls';
import {DisplayView} from './DisplayView';
import {MarkdownView} from './MarkdownView';
import {cardsOfTab, gridStyle} from './dashboardLayout';
import {applyMarkClick, crossFilterChips, filterChoices, filtersFor, removeCrossFilter, selectedMarkFor, defaultFilterValues, NO_INTERACTION} from './jobModel';

export const ROW_PX = 28;
/** Presentation sizes for a wall screen: the grid rows and the text grow by the factor (AN-DASH-09). */
export const TV_PRESETS = [{value: '1', label: gettext('Normal size')}, {value: '1.5', label: gettext('TV 1080p')}, {value: '2', label: gettext('TV 4K')}];
const chipStyle = {display: 'inline-flex', alignItems: 'center', gap: 0.5, padding: '2px 8px', borderRadius: 12, fontSize: '0.75rem', background: 'var(--sr-selection, #dbeafe)'};

function FilterControl({filter, value, options, onChange}) {
  const label = filter.pinned ? `${filter.label} (${gettext('pinned')})` : filter.label;
  const locked = Boolean(filter.pinned);
  if (filter.widget === 'search') {
    return <TextField label={label} disabled={locked} value={value?.contains || ''} onChange={(e) => onChange({contains: e.target.value})} />;
  }
  if (filter.widget === 'range') {
    return (
      <Box role="group" aria-label={label} sx={{display: 'flex', gap: 0.5}}>
        <TextField label={`${label}: ${gettext('from')}`} disabled={locked} value={value?.from || ''} onChange={(e) => onChange({...(value || {}), from: e.target.value})} />
        <TextField label={`${label}: ${gettext('to')}`} disabled={locked} value={value?.to || ''} onChange={(e) => onChange({...(value || {}), to: e.target.value})} />
      </Box>
    );
  }
  if (filter.widget === 'multi') {
    const chosen = [].concat(value || []);
    return (
      <MultiSelect label={label} size="small" disabled={locked} options={(options || []).map((v) => ({value: v, label: v}))}
        value={chosen.map((v) => ({value: v, label: v}))} isOptionEqualToValue={(a, b) => a.value === b.value}
        onChange={(next) => onChange(next.map((x) => x.value))} sx={{minWidth: 180}} />
    );
  }
  return (
    <Select label={label} value={value || ''} disabled={locked} onChange={onChange}
      options={[{value: '', label: gettext('(all)')}, ...(options || []).map((v) => ({value: v, label: v}))]} />
  );
}
FilterControl.propTypes = {filter: PropTypes.object.isRequired, value: PropTypes.any, options: PropTypes.array, onChange: PropTypes.func.isRequired};

export function DashboardView({client, job, dashboard, viewKey = 0, typedFilters, setTypedFilters, filterOptions = {}, inter = NO_INTERACTION, setInter, onDrill = null}) {
  const [tab, setTab] = useState(dashboard.tabs?.[0]?.id || 'main');
  const [full, setFull] = useState(false);
  const [present, setPresent] = useState(false);
  const [scale, setScale] = useState('1');
  const factor = present ? Number(scale) || 1 : 1;
  const [tick, setTick] = useState(0);
  const refresh = dashboard.auto_refresh || 0;

  // The author's defaults apply when the dashboard opens; the viewer's changes are their own and are never saved.
  useEffect(() => {
    setTab(dashboard.tabs?.[0]?.id || 'main');
    setTypedFilters(defaultFilterValues(dashboard));
  }, [dashboard.id, dashboard.name]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!refresh) return undefined;
    const timer = setInterval(() => setTick((n) => n + 1), refresh * 1000);
    return () => clearInterval(timer);
  }, [refresh]);

  const choices = filterChoices(typedFilters);
  const cards = useMemo(() => cardsOfTab(dashboard.cards || [], tab), [dashboard.cards, tab]);
  const tabs = dashboard.tabs || [{id: 'main', title: 'Main'}];
  const chips = crossFilterChips(inter);
  const shell = full ? {position: 'fixed', inset: 0, zIndex: 1300, background: 'var(--sr-surface, #fff)', overflow: 'auto', p: 2} : {};

  return (
    <Box sx={shell} aria-label={gettext('Dashboard view')}>
      <Box sx={{display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', mb: 1}}>
        <Box sx={{fontWeight: 700, flex: 1}}>{dashboard.title || dashboard.name}</Box>
        {refresh > 0 && <span style={{fontSize: '0.75rem'}}>{`${gettext('Refreshes every')} ${refresh >= 60 ? `${refresh / 60} ${gettext('min')}` : `${refresh} s`}`}</span>}
        <Button aria-label={full ? gettext('Leave full screen') : gettext('Full screen')} onClick={() => setFull(!full)}>{full ? gettext('Leave full screen') : gettext('Full screen')}</Button>
        {present && <Select label={gettext('Screen size')} value={scale} onChange={setScale} options={TV_PRESETS} />}
        <Button aria-pressed={present} onClick={() => setPresent(!present)}>{present ? gettext('Show controls') : gettext('Presentation')}</Button>
      </Box>
      {!present && (dashboard.links || []).length > 0 && (
        <Box sx={{display: 'flex', gap: 1.5, flexWrap: 'wrap', mb: 1, fontSize: '0.8125rem'}} aria-label={gettext('Links')}>
          {dashboard.links.map((l, i) => <a key={i} href={l.href} target="_blank" rel="noopener noreferrer">{l.label}</a>)}
        </Box>
      )}
      {tabs.length > 1 && (
        <Box role="tablist" aria-label={gettext('Dashboard tabs')} sx={{display: 'flex', gap: '2px', borderBottom: '1px solid var(--sr-border-subtle)', mb: 1}}>
          {tabs.map((t) => (
            <Box key={t.id} role="tab" aria-selected={tab === t.id} tabIndex={0} onClick={() => setTab(t.id)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setTab(t.id); }}
              sx={{px: 1.5, py: 0.75, cursor: 'pointer', fontSize: '0.8125rem', fontWeight: tab === t.id ? 600 : 400,
                borderBottom: tab === t.id ? '2px solid var(--sr-accent, #0f62fe)' : '2px solid transparent'}}>{t.title}</Box>
          ))}
        </Box>
      )}
      {!present && dashboard.filters.length > 0 && (
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap', mb: 1, alignItems: 'flex-end'}} aria-label={gettext('Filters')}>
          {dashboard.filters.map((f) => (
            <FilterControl key={f.column} filter={f} value={typedFilters[f.column]} options={filterOptions[f.column]}
              onChange={(v) => setTypedFilters((cur) => ({...cur, [f.column]: v}))} />
          ))}
        </Box>
      )}
      {!present && chips.length > 0 && (
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap', mb: 1, alignItems: 'center'}} aria-label={gettext('Cross filters')}>
          {chips.map((c) => (
            <Box key={c.column} sx={chipStyle}>
              <span>{c.text}</span>
              <button type="button" aria-label={`${gettext('Remove')} ${c.text}`} onClick={() => setInter((cur) => removeCrossFilter(cur, c.column))}
                style={{border: 'none', background: 'transparent', cursor: 'pointer'}}>×</button>
            </Box>
          ))}
          <Button onClick={() => setInter(NO_INTERACTION)}>{gettext('Clear')}</Button>
        </Box>
      )}
      <Box role="region" aria-label={gettext('Dashboard grid')} sx={{display: 'grid', gap: '8px', gridTemplateColumns: 'repeat(24, minmax(0, 1fr))', gridAutoRows: `${ROW_PX * factor}px`, fontSize: `${factor}em`}}>
        {cards.map((c) => {
          const style = {...gridStyle(c), minWidth: 0, overflow: 'hidden'};
          if (c.kind === 'text') return <Box key={c.id} sx={style}><MarkdownView text={c.text} /></Box>;
          if (c.kind === 'metric') {
            return (
              <Box key={c.id} sx={{...style, border: '1px solid var(--sr-border-subtle)', p: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
                <span style={{fontSize: '0.75rem'}}>{c.title}</span>
                <b style={{fontSize: '1.5rem'}}>{`${c.value}${c.unit ? ` ${c.unit}` : ''}`}</b>
                <span style={{fontSize: '0.6875rem', color: 'var(--sr-text-muted)'}}>
                  {`${gettext('Snapshot')}${c.as_of ? ` ${gettext('as of')} ${c.as_of}` : ''}${c.source ? `, ${c.source}` : ''}`}
                </span>
              </Box>
            );
          }
          const shown = job.displays.find((d) => d.name === c.display);
          if (!shown) return null;
          const click = c.click || shown.click || 'cross_filter';
          return (
            <Box key={c.id} sx={style}>
              <DisplayView compact client={client} jobId={job.job_id} display={shown} refreshKey={viewKey + tick}
                filters={filtersFor(shown.name, choices, inter, dashboard)} height={Math.max(120, c.h * ROW_PX * factor - 28)} selectedMark={selectedMarkFor(shown, inter)}
                onMark={click === 'none' ? null : (m) => setInter((cur) => applyMarkClick(cur, {display: {...shown, click}, ...m}))} onDrill={onDrill} />
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

DashboardView.propTypes = {
  client: PropTypes.object.isRequired, job: PropTypes.object.isRequired, dashboard: PropTypes.object.isRequired, viewKey: PropTypes.number,
  typedFilters: PropTypes.object.isRequired, setTypedFilters: PropTypes.func.isRequired, filterOptions: PropTypes.object, inter: PropTypes.object,
  setInter: PropTypes.func.isRequired, onDrill: PropTypes.func,
};
