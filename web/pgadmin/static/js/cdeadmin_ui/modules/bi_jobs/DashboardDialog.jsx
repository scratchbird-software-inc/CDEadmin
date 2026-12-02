/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The dashboard designer (docs/ANALYTICS_MODULE.md AN-DASH-01 to 07, 14, AN-Q-16; mockup 29): tabs (up to 16), a 24-column grid of cards (a display,
 * markdown text or a static metric panel), filters that keep their type, widget, default, pin and targets, links, auto refresh, and undo and redo.
 * Every card is moved and resized with buttons (so it works from the keyboard and with a screen reader) and shown on a scaled grid; the grid never
 * lets a card leave it or cover another, and the server checks the same rules on save.
 */

import {useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {MultiSelect} from '../../primitives/AdvancedControls';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {dashboardColumns, dashboardFromState, stateFromDashboard} from './jobModel';
import {
  GRID_COLUMNS, MAX_TABS, addCard, addTab, canRedo, canUndo, cardsOfTab, gridStyle, history, moveCard, moveToTab, record, redo, removeCard,
  removeTab, resizeCard, undo,
} from './dashboardLayout';

const FILTER_TYPES = [{value: 'values', label: gettext('Choose from values')}, {value: 'text', label: gettext('Text contains')},
  {value: 'number', label: gettext('Number range')}, {value: 'date', label: gettext('Date range')}];
const WIDGETS = {values: [{value: 'select', label: gettext('One value')}, {value: 'multi', label: gettext('Several values')}], text: [{value: 'search', label: gettext('Search box')}],
  number: [{value: 'range', label: gettext('From and to')}], date: [{value: 'range', label: gettext('From and to')}]};
export const REFRESH_CHOICES = [{value: '0', label: gettext('Off')}, {value: '30', label: gettext('Every 30 seconds')}, {value: '60', label: gettext('Every minute')},
  {value: '300', label: gettext('Every 5 minutes')}, {value: '900', label: gettext('Every 15 minutes')}, {value: '1800', label: gettext('Every 30 minutes')},
  {value: '3600', label: gettext('Every hour')}];
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const SECTIONS = [{id: 'layout', label: gettext('Layout')}, {id: 'filters', label: gettext('Filters')}, {id: 'links', label: gettext('Links & refresh')}];

function cardLabel(card) {
  if (card.kind === 'display') return card.title || card.display;
  if (card.kind === 'text') return (card.text || '').split('\n')[0].slice(0, 40) || gettext('Text');
  return `${card.title}: ${card.value}`;
}

export function DashboardDialog({open, job, dashboard, onSave, onClose, busy = false, error = ''}) {
  const [h, setH] = useState(() => history(stateFromDashboard(null)));
  const [section, setSection] = useState('layout');
  const [tab, setTab] = useState('main');
  const [selected, setSelected] = useState('');
  const [note, setNote] = useState('');
  const [newDisplay, setNewDisplay] = useState('');
  const s = h.present;
  const gridRef = useRef(null);
  const drag = useRef(null);
  const edit = (patch) => setH((cur) => record(cur, {...cur.present, ...patch}));

  useEffect(() => {
    if (!open) return;
    const initial = stateFromDashboard(dashboard);
    setH(history(initial));
    setTab(initial.tabs[0].id);
    setSelected('');
    setNote('');
    setSection('layout');
    setNewDisplay('');
  }, [open, dashboard]);

  const displays = job?.displays || [];
  const inTab = cardsOfTab(s.cards, tab);
  const card = s.cards.find((c) => c.id === selected);
  const shownDisplays = [...new Set(s.cards.filter((c) => c.kind === 'display').map((c) => c.display))];
  const columns = useMemo(() => dashboardColumns(job, shownDisplays), [job, shownDisplays.join('|')]); // eslint-disable-line react-hooks/exhaustive-deps
  const rows = Math.max(8, ...inTab.map((c) => c.y + c.h));
  const apply = (result) => { setNote(result.ok ? '' : result.reason); if (result.ok) edit({cards: result.cards}); };

  const add = (kind) => {
    const base = kind === 'display' ? {kind, display: newDisplay || displays[0]?.name} : kind === 'text' ? {kind, text: gettext('Text'), w: 24, h: 3} :
      {kind, title: gettext('Metric'), value: '0', unit: '', source: '', as_of: '', w: 6, h: 4};
    if (kind === 'display' && !base.display) { setNote(gettext('Add a display to the job first.')); return; }
    const result = addCard(s.cards, base, tab);
    setNote(result.ok ? '' : result.reason);
    if (result.ok) { edit({cards: result.cards}); setSelected(result.cards[result.cards.length - 1].id); }
  };
  const patchCard = (patch) => edit({cards: s.cards.map((c) => (c.id === selected ? {...c, ...patch} : c))});
  const patchFilter = (i, patch) => edit({filters: s.filters.map((f, j) => (j === i ? {...f, ...patch} : f))});
  // Dragging a card (or its corner) moves (or resizes) it by whole grid cells; the buttons below do the same, so nothing needs a pointer.
  const cell = () => {
    const box = gridRef.current?.getBoundingClientRect?.();
    return {w: box && box.width ? (box.width - 4) / GRID_COLUMNS : 0, h: 24};
  };
  const startDrag = (event, c, mode) => {
    event.stopPropagation();
    drag.current = {id: c.id, mode, x: event.clientX, y: event.clientY};
    setSelected(c.id);
  };
  const endDrag = (event) => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    const size = cell();
    if (!size.w) return;
    const dx = Math.round((event.clientX - d.x) / size.w);
    const dy = Math.round((event.clientY - d.y) / size.h);
    if (dx || dy) apply(d.mode === 'resize' ? resizeCard(s.cards, d.id, dx, dy) : moveCard(s.cards, d.id, dx, dy));
  };
  const submit = () => onSave(dashboardFromState(s));
  const valid = s.name.trim() && s.cards.length > 0;                      // a dashboard of text and metric panels alone is a dashboard

  return (
    <Dialog open={open} title={dashboard ? `${gettext('Dashboard')}: ${dashboard.name}` : gettext('New dashboard')} size="large" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={!canUndo(h)} aria-label={gettext('Undo')} onClick={() => setH(undo)}>{gettext('Undo')}</Button>
          <Button disabled={!canRedo(h)} aria-label={gettext('Redo')} onClick={() => setH(redo)}>{gettext('Redo')}</Button>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!valid} onClick={submit}>{gettext('Save dashboard')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Box sx={{display: 'flex', gap: 1}}>
          <TextField autoFocus required label={gettext('Name')} value={s.name} onChange={(e) => edit({name: e.target.value})} />
          <TextField label={gettext('Title')} value={s.title} onChange={(e) => edit({title: e.target.value})} />
        </Box>
        <Box role="tablist" sx={{display: 'flex', gap: '2px', borderBottom: '1px solid var(--sr-border-subtle)'}}>
          {SECTIONS.map((t) => (
            <Box key={t.id} role="tab" aria-selected={section === t.id} tabIndex={0} onClick={() => setSection(t.id)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setSection(t.id); }}
              sx={{px: 1.5, py: 0.75, cursor: 'pointer', fontSize: '0.8125rem', fontWeight: section === t.id ? 600 : 400,
                borderBottom: section === t.id ? '2px solid var(--sr-accent, #0f62fe)' : '2px solid transparent'}}>{t.label}</Box>
          ))}
        </Box>
        {note && <Banner status="warning" onClose={() => setNote('')}>{note}</Banner>}

        {section === 'layout' && (
          <>
            <Box role="tablist" aria-label={gettext('Dashboard tabs')} sx={{display: 'flex', gap: 0.5, flexWrap: 'wrap', alignItems: 'center'}}>
              {s.tabs.map((t) => (
                <Button key={t.id} role="tab" aria-selected={tab === t.id} intent={tab === t.id ? 'primary' : 'neutral'} onClick={() => { setTab(t.id); setSelected(''); }}>{t.title}</Button>
              ))}
              <Button disabled={s.tabs.length >= MAX_TABS} onClick={() => {
                const result = addTab(s.tabs, `${gettext('Tab')} ${s.tabs.length + 1}`);
                if (result.ok) { edit({tabs: result.tabs}); setTab(result.id); } else setNote(result.reason);
              }}>{gettext('Add tab')}</Button>
              <TextField label={gettext('Tab title')} value={s.tabs.find((t) => t.id === tab)?.title || ''}
                onChange={(e) => edit({tabs: s.tabs.map((t) => (t.id === tab ? {...t, title: e.target.value} : t))})} />
              <Button disabled={s.tabs.length <= 1} onClick={() => {
                const result = removeTab(s.tabs, s.cards, tab);
                if (result.ok) { edit({tabs: result.tabs, cards: result.cards}); setTab(result.tabs[0].id); setNote(gettext('The cards of the removed tab moved to the first tab.')); }
              }}>{gettext('Remove tab')}</Button>
            </Box>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <Select label={gettext('Display')} value={newDisplay || displays[0]?.name || ''} onChange={setNewDisplay} options={displays.map((d) => ({value: d.name, label: d.name}))} />
              <Button disabled={!displays.length} onClick={() => add('display')}>{gettext('Add display card')}</Button>
              <Button onClick={() => add('text')}>{gettext('Add text card')}</Button>
              <Button onClick={() => add('metric')}>{gettext('Add metric panel')}</Button>
              <span style={hint}>{`${s.cards.length}/100 ${gettext('cards')}`}</span>
            </Box>
            <Box role="group" aria-label={gettext('Dashboard grid')} ref={gridRef} onPointerUp={endDrag}
              sx={{display: 'grid', gap: '2px', gridTemplateColumns: `repeat(${GRID_COLUMNS}, minmax(0, 1fr))`, gridAutoRows: '22px', border: '1px solid var(--sr-border-subtle)',
                p: '2px', minHeight: rows * 22, background: 'var(--sr-surface-sunken, #f4f4f4)'}}>
              {inTab.map((c) => (
                <Box key={c.id} component="button" type="button" aria-label={`${cardLabel(c)} (${c.kind})`} aria-pressed={selected === c.id} onClick={() => setSelected(c.id)}
                  onPointerDown={(e) => startDrag(e, c, 'move')}
                  sx={{...gridStyle(c), position: 'relative', touchAction: 'none', border: selected === c.id ? '2px solid var(--sr-accent, #0f62fe)' : '1px solid var(--sr-border-subtle)', background: 'var(--sr-surface, #fff)',
                    overflow: 'hidden', fontSize: '0.75rem', textAlign: 'left', cursor: 'pointer', p: '2px 4px'}}>
                  <b>{cardLabel(c)}</b><br /><span style={hint}>{c.kind === 'display' ? (job?.displays.find((d) => d.name === c.display)?.chart_type || '') : c.kind}</span>
                  <span role="presentation" data-resize-handle={c.id} onPointerDown={(e) => startDrag(e, c, 'resize')}
                    style={{position: 'absolute', right: 0, bottom: 0, width: 10, height: 10, cursor: 'nwse-resize', background: 'var(--sr-accent, #0f62fe)'}} />
                </Box>
              ))}
            </Box>
            {!inTab.length && <span style={hint}>{gettext('This tab has no cards. Add a display, a text card or a metric panel.')}</span>}
            {card && (
              <Box role="group" aria-label={gettext('Selected card')} sx={{display: 'grid', gap: 1, border: '1px solid var(--sr-border-subtle)', p: 1}}>
                <Box sx={{fontWeight: 600}}>{cardLabel(card)}</Box>
                <Box sx={{display: 'flex', gap: 0.5, flexWrap: 'wrap', alignItems: 'center'}}>
                  <Button aria-label={gettext('Move left')} onClick={() => apply(moveCard(s.cards, card.id, -1, 0))}>←</Button>
                  <Button aria-label={gettext('Move right')} onClick={() => apply(moveCard(s.cards, card.id, 1, 0))}>→</Button>
                  <Button aria-label={gettext('Move up')} onClick={() => apply(moveCard(s.cards, card.id, 0, -1))}>↑</Button>
                  <Button aria-label={gettext('Move down')} onClick={() => apply(moveCard(s.cards, card.id, 0, 1))}>↓</Button>
                  <Button aria-label={gettext('Narrower')} onClick={() => apply(resizeCard(s.cards, card.id, -1, 0))}>{gettext('Narrower')}</Button>
                  <Button aria-label={gettext('Wider')} onClick={() => apply(resizeCard(s.cards, card.id, 1, 0))}>{gettext('Wider')}</Button>
                  <Button aria-label={gettext('Shorter')} onClick={() => apply(resizeCard(s.cards, card.id, 0, -1))}>{gettext('Shorter')}</Button>
                  <Button aria-label={gettext('Taller')} onClick={() => apply(resizeCard(s.cards, card.id, 0, 1))}>{gettext('Taller')}</Button>
                  <span style={hint}>{`x ${card.x}, y ${card.y}, ${card.w} ${gettext('wide')}, ${card.h} ${gettext('high')}`}</span>
                </Box>
                {s.tabs.length > 1 && (
                  <Select label={gettext('On tab')} value={card.tab} options={s.tabs.map((t) => ({value: t.id, label: t.title}))}
                    onChange={(v) => { const result = moveToTab(s.cards, card.id, v); apply(result); if (result.ok) setTab(v); }} />
                )}
                {card.kind === 'display' && (
                  <>
                    <TextField label={gettext('Card title')} value={card.title || ''} onChange={(e) => patchCard({title: e.target.value || undefined})} />
                    <Select label={gettext('Clicking a mark')} value={card.click || 'inherit'}
                      options={[{value: 'inherit', label: gettext('As the display says')}, {value: 'cross_filter', label: gettext('Filters the other cards')},
                        {value: 'highlight', label: gettext('Only highlights')}, {value: 'none', label: gettext('Does nothing')}]}
                      onChange={(v) => patchCard({click: v === 'inherit' ? undefined : v})} />
                  </>
                )}
                {card.kind === 'text' && (
                  <>
                    <TextField multiline minRows={4} label={gettext('Text (markdown, no HTML)')} value={card.text} onChange={(e) => patchCard({text: e.target.value})} />
                    <span style={hint}>{`${card.text.length}/20000`}</span>
                  </>
                )}
                {card.kind === 'metric' && (
                  <>
                    <Banner status="info">{gettext('A metric panel is a snapshot of a value at a time. It never claims to be live.')}</Banner>
                    <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
                      <TextField label={gettext('Title')} value={card.title} onChange={(e) => patchCard({title: e.target.value})} />
                      <TextField label={gettext('Value')} value={card.value} onChange={(e) => patchCard({value: e.target.value})} />
                      <TextField label={gettext('Unit')} value={card.unit || ''} onChange={(e) => patchCard({unit: e.target.value})} />
                      <TextField label={gettext('Taken from')} value={card.source || ''} onChange={(e) => patchCard({source: e.target.value})} />
                      <TextField label={gettext('As of')} value={card.as_of || ''} onChange={(e) => patchCard({as_of: e.target.value})} />
                    </Box>
                  </>
                )}
                <Box><Button intent="danger" onClick={() => { edit({cards: removeCard(s.cards, card.id)}); setSelected(''); }}>{gettext('Remove card')}</Button></Box>
              </Box>
            )}
          </>
        )}

        {section === 'filters' && (
          <>
            {s.filters.map((f, i) => (
              <Box key={i} role="group" aria-label={`${gettext('Filter')} ${i + 1}`} sx={{display: 'grid', gap: 1, border: '1px solid var(--sr-border-subtle)', p: 1}}>
                <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'flex-end'}}>
                  <Select label={`${gettext('Column')} ${i + 1}`} value={f.column} options={columns.map((c) => ({value: c, label: c}))}
                    onChange={(v) => patchFilter(i, {column: v, label: f.label === f.column ? v : f.label})} />
                  <TextField label={`${gettext('Label')} ${i + 1}`} value={f.label} onChange={(e) => patchFilter(i, {label: e.target.value})} />
                  <Select label={`${gettext('Kind')} ${i + 1}`} value={f.type} options={FILTER_TYPES} onChange={(v) => patchFilter(i, {type: v, widget: WIDGETS[v][0].value})} />
                  <Select label={`${gettext('Control')} ${i + 1}`} value={f.widget} options={WIDGETS[f.type]} onChange={(v) => patchFilter(i, {widget: v})} />
                  <TextField label={`${gettext('Default')} ${i + 1}`} value={Array.isArray(f.default) ? f.default.join(', ') : (f.default || '')}
                    onChange={(e) => { const t = e.target.value; patchFilter(i, {default: f.widget === 'multi' ? t.split(',').map((x) => x.trim()).filter(Boolean) : t || undefined}); }} />
                  <Checkbox label={gettext('Pinned by the author')} checked={Boolean(f.pinned)} onChange={(on) => patchFilter(i, {pinned: on || undefined})} />
                  <Button onClick={() => edit({filters: s.filters.filter((_, j) => j !== i)})}>{`${gettext('Remove filter')} ${i + 1}`}</Button>
                </Box>
                <MultiSelect label={`${gettext('Applies to')} ${i + 1}`} size="small" options={shownDisplays.map((d) => ({value: d, label: d}))}
                  value={(f.targets || []).map((d) => ({value: d, label: d}))} isOptionEqualToValue={(a, b) => a.value === b.value}
                  onChange={(next) => patchFilter(i, {targets: next.length ? next.map((x) => x.value) : undefined})} />
              </Box>
            ))}
            <Box><Button disabled={!columns.length} onClick={() => {
              const column = columns.find((c) => !s.filters.some((f) => f.column === c));
              if (column) edit({filters: [...s.filters, {column, label: column, type: 'values', widget: 'select'}]});
            }}>{gettext('Add filter')}</Button></Box>
            <span style={hint}>{gettext('A filter applies to every display that has its column, or only to the displays you choose. Its value is the viewer\'s own unless the author pins it. Saving never changes a filter\'s kind, control, default or targets.')}</span>
          </>
        )}

        {section === 'links' && (
          <>
            {s.links.map((l, i) => (
              <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
                <TextField label={`${gettext('Link text')} ${i + 1}`} value={l.label} onChange={(e) => edit({links: s.links.map((x, j) => (j === i ? {...x, label: e.target.value} : x))})} />
                <TextField label={`${gettext('Address')} ${i + 1}`} value={l.href} onChange={(e) => edit({links: s.links.map((x, j) => (j === i ? {...x, href: e.target.value} : x))})} />
                <Button onClick={() => edit({links: s.links.filter((_, j) => j !== i)})}>{`${gettext('Remove link')} ${i + 1}`}</Button>
              </Box>
            ))}
            <Box><Button disabled={s.links.length >= 64} onClick={() => edit({links: [...s.links, {label: '', href: 'https://'}]})}>{gettext('Add link')}</Button></Box>
            <span style={hint}>{gettext('Only http and https addresses; up to 64 links.')}</span>
            <Select label={gettext('Refresh the displays automatically')} value={String(s.autoRefresh)} options={REFRESH_CHOICES} onChange={(v) => edit({autoRefresh: Number(v)})}
              helperText={gettext('The viewer reads the data again at this interval; a refresh of the cache is separate.')} />
          </>
        )}
      </Stack>
    </Dialog>
  );
}

DashboardDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, dashboard: PropTypes.object, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
