/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Home of a module (docs/UI_PATTERNS.md section 3, docs/UI_HOME_DESIGNS.md): real content in the standard bands, in the same order in every module, so a module never
// opens to an empty area. The bands are At a glance, Needs attention with Continue where you left off, Start something, the module's own panels and Learn. A band with nothing in
// it says what would appear there and offers one action (section 3.3); a figure Studio cannot know is shown as unknown, never as zero (rule of section 3.1). A new person (nothing to
// continue and no figures above zero) sees Start something and Learn first; a returning person sees the figures and attention first (section 3.2). Loading never blocks: the page
// shows its bands at once and fills them as the data arrives, and a source that failed says so in the band instead of leaving it blank.

import {useEffect, useState} from 'react';
import {Button} from '../../primitives/Button';
import {Checkbox} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import PropTypes from 'prop-types';
import {Box, Stack} from '../../primitives/Layout';
import {StatusMark} from '../../status/StatusMark';
import gettext from 'sources/gettext';

// "12 min ago", "1 h ago", "yesterday", "3 days ago", then the date: what the mockups show beside a row. Anything that is not a date is shown as it is.
export function whenText(stamp, now = Date.now()) {
  if (!stamp) return '';
  const at = Date.parse(stamp);
  if (Number.isNaN(at)) return String(stamp);
  const minutes = Math.round((now - at) / 60000);
  if (minutes < -60) {                                              // a date still to come (a renewal, a next run)
    const ahead = Math.round(-minutes / 60);
    return ahead < 24 ? `${gettext('in')} ${ahead} ${gettext('h')}` : `${gettext('in')} ${Math.round(ahead / 24)} ${gettext('days')}`;
  }
  if (minutes < 1) return gettext('just now');
  if (minutes < 60) return `${minutes} ${gettext('min ago')}`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} ${gettext('h ago')}`;
  const days = Math.round(hours / 24);
  if (days === 1) return gettext('yesterday');
  if (days < 14) return `${days} ${gettext('days ago')}`;
  return new Date(at).toISOString().slice(0, 10);
}

const TONE = {ok: 'success.main', warn: 'warning.main', bad: 'error.main', neutral: 'text.primary'};
const SEVERITY_STATE = {critical: 'failed', warning: 'warning', info: 'ok'};

function Band({title, children, action}) {
  return (
    <Box component="section" aria-label={title} sx={{marginBottom: '20px'}}>
      <Box sx={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline'}}>
        <h3 style={{margin: '0 0 8px', fontSize: '0.6875rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--sr-text-secondary)'}}>{title}</h3>
        {action}
      </Box>
      {children}
    </Box>
  );
}
Band.propTypes = {title: PropTypes.string.isRequired, children: PropTypes.node, action: PropTypes.node};

function Empty({text, action}) {
  return (
    <Box role="note" sx={{padding: 1.5, border: '1px dashed', borderColor: 'divider', borderRadius: 1}}>
      <div>{text}</div>
      {action ? <div style={{marginTop: 6}}>{action}</div> : null}
    </Box>
  );
}
Empty.propTypes = {text: PropTypes.string.isRequired, action: PropTypes.node};

function Glance({items}) {
  return (
    <Box role="list" sx={{display: 'flex', flexWrap: 'wrap', gap: 1}}>
      {items.map((item) => {
        const body = (
          <>
            <div style={{fontSize: '1.5rem', fontWeight: 700, lineHeight: 1.15}}>{item.unknown ? '?' : item.value}</div>
            <div style={{fontSize: '0.75rem', color: 'var(--sr-text-secondary)'}}>{item.label}</div>
            {item.unknown ? <div style={{fontSize: '0.65rem', letterSpacing: '0.05em', textTransform: 'uppercase', color: 'var(--sr-text-muted)'}}>{gettext('Unknown')}</div> : null}
          </>);
        const sx = {minWidth: 118, padding: '8px 14px', border: '1px solid', borderColor: 'divider', borderRadius: 2, textAlign: 'left',
          color: item.unknown ? 'text.secondary' : TONE[item.tone || 'neutral'], background: 'var(--sr-surface-subtle)', font: 'inherit'};
        return item.onClick
          ? <Box key={item.id} role="listitem" component="button" type="button" onClick={item.onClick} aria-label={`${item.unknown ? gettext('Unknown') : item.value} ${item.label}`} sx={{...sx, cursor: 'pointer'}}>{body}</Box>
          : <Box key={item.id} role="listitem" aria-label={`${item.unknown ? gettext('Unknown') : item.value} ${item.label}`} sx={sx}>{body}</Box>;
      })}
    </Box>
  );
}
Glance.propTypes = {items: PropTypes.array.isRequired};

function Rows({items, kind}) {
  return (
    <Box component="ul" aria-label={kind} sx={{listStyle: 'none', margin: 0, padding: 0}}>
      {items.slice(0, 5).map((item) => (
        <Box component="li" key={item.id} sx={{display: 'flex', gap: 1, alignItems: 'baseline', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid', borderColor: 'divider', fontSize: '0.8125rem'}}>
          <span>
            {item.severity ? <><StatusMark state={SEVERITY_STATE[item.severity] || 'unknown'} />{' '}</> : null}
            {item.onOpen ? <button type="button" onClick={item.onOpen} style={{all: 'unset', cursor: 'pointer', textDecoration: 'underline'}}>{item.label}</button> : item.label}
            {item.detail ? <small style={{color: 'var(--sr-text-muted)'}}>{` ${item.detail}`}</small> : null}
          </span>
          {item.when ? <small style={{color: 'var(--sr-text-muted)', whiteSpace: 'nowrap'}}>{whenText(item.when)}</small> : null}
        </Box>))}
    </Box>
  );
}
Rows.propTypes = {items: PropTypes.array.isRequired, kind: PropTypes.string.isRequired};

function Tiles({items}) {
  return (
    <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: '8px'}}>
      {items.map((tile) => (
        <Box key={tile.id} component="button" type="button" onClick={tile.onClick} disabled={!tile.onClick || tile.disabled}
          sx={{textAlign: 'left', padding: '12px 14px', border: '1px solid', borderColor: 'divider', borderRadius: 2, background: 'var(--sr-surface-card)', color: 'text.primary', font: 'inherit',
            cursor: tile.onClick && !tile.disabled ? 'pointer' : 'not-allowed', opacity: tile.onClick && !tile.disabled ? 1 : 0.6}}>
          <div style={{fontWeight: 600, fontSize: '0.8125rem'}}>{tile.label}</div>
          <div style={{fontSize: '0.75rem', color: 'var(--sr-text-secondary)'}}>{tile.disabled && tile.reason ? tile.reason : tile.hint}</div>
        </Box>))}
    </Box>
  );
}
Tiles.propTypes = {items: PropTypes.array.isRequired};

function Panels({items}) {
  return (
    <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '8px'}}>
      {items.map((panel) => (
        <Box key={panel.id} role="group" aria-label={panel.title} sx={{padding: '12px 14px', border: '1px solid', borderColor: 'divider', borderRadius: 2, background: 'var(--sr-surface-card)'}}>
          <div style={{fontWeight: 600, marginBottom: 4}}>{panel.title}</div>
          {panel.note ? <div style={{fontSize: '0.8125rem', color: 'var(--sr-text-secondary)'}}>{panel.note}</div> : null}
          {panel.bar ? (
            <Box role="img" aria-label={panel.bar.map((s) => `${s.value} ${s.label}`).join(', ')} sx={{display: 'flex', height: 10, borderRadius: 5, overflow: 'hidden', margin: '8px 0', background: 'rgba(128,128,128,0.25)'}}>
              {panel.bar.filter((s) => s.value > 0).map((s) => <Box key={s.label} sx={{flex: s.value, background: s.color || 'text.secondary'}} />)}
            </Box>) : null}
          {panel.bar ? <div style={{fontSize: '0.8rem'}}>{panel.bar.map((s) => `${s.label} ${s.value}`).join(' · ')}</div> : null}
          {(panel.lines || []).map((line) => (
            <div key={line.id} style={{display: 'flex', justifyContent: 'space-between', gap: 8, padding: '3px 0'}}>
              <span>{line.state ? <><StatusMark state={line.state} />{' '}</> : null}{line.label}</span>
              {line.detail ? <small style={{opacity: 0.8}}>{line.detail}</small> : null}
            </div>))}
          {panel.empty && !(panel.lines || []).length && !panel.bar ? <div role="note">{panel.empty}</div> : null}
        </Box>))}
    </Box>
  );
}
Panels.propTypes = {items: PropTypes.array.isRequired};

function Learn({items}) {
  return (
    <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: '8px'}}>
      {items.map((item) => (
        <Box key={item.id} sx={{padding: '12px 14px', border: '1px solid', borderColor: 'divider', borderRadius: 2}}>
          <div style={{fontWeight: 600, fontSize: '0.8125rem'}}>{item.label}</div>
          <div style={{fontSize: '0.75rem', color: 'var(--sr-text-secondary)'}}>{item.hint}</div>
        </Box>))}
    </Box>
  );
}
Learn.propTypes = {items: PropTypes.array.isRequired};

// Customise (docs/UI_PATTERNS.md section 3.4): the person can hide a band, reorder the bands and reset to the default. The choice is a per-viewer convenience kept in this browser
// (nothing a person needs is lost if it is cleared); the order is by use until the person sets one.
const BAND_IDS = ['glance', 'lists', 'start', 'panels', 'learn'];
const storageKey = (moduleId) => `cdeadmin.home.${moduleId}`;

export function readLayout(moduleId) {
  try {
    const raw = JSON.parse(window.localStorage.getItem(storageKey(moduleId)) || 'null');
    if (raw && Array.isArray(raw.order) && Array.isArray(raw.hidden)) {
      const order = raw.order.filter((id) => BAND_IDS.includes(id));
      return {order: [...order, ...BAND_IDS.filter((id) => !order.includes(id))], hidden: raw.hidden.filter((id) => BAND_IDS.includes(id))};
    }
  } catch (e) { /* storage may be blocked */ }
  return null;
}

export function writeLayout(moduleId, layout) {
  try {
    if (layout) window.localStorage.setItem(storageKey(moduleId), JSON.stringify(layout)); else window.localStorage.removeItem(storageKey(moduleId));
  } catch (e) { /* storage may be blocked */ }
}

export const HOME_CUSTOMISE_EVENT = 'cdeadmin:home-customise';

function CustomiseDialog({open, layout, names, onChange, onReset, onClose}) {
  return (
    <Dialog open={open} title={gettext('Customise this Home')} size="medium" onClose={onClose}
      actions={<><Button onClick={onReset}>{gettext('Reset to the default')}</Button><Button intent="primary" onClick={onClose}>{gettext('Done')}</Button></>}>
      <p style={{margin: '0 0 8px'}}>{gettext('Show or hide a band and change its order. This is kept in this browser.')}</p>
      <ol aria-label={gettext('Bands')} style={{margin: 0, paddingLeft: 20}}>
        {layout.order.map((id, i) => (
          <li key={id} style={{display: 'flex', gap: 8, alignItems: 'center', padding: '4px 0'}}>
            <Checkbox label={names[id]} checked={!layout.hidden.includes(id)}
              onChange={(checked) => onChange({...layout, hidden: checked ? layout.hidden.filter((h) => h !== id) : [...layout.hidden, id]})} />
            <Button aria-label={`${gettext('Move up')} ${names[id]}`} disabled={i === 0} onClick={() => { const o = [...layout.order]; [o[i - 1], o[i]] = [o[i], o[i - 1]]; onChange({...layout, order: o}); }}>↑</Button>
            <Button aria-label={`${gettext('Move down')} ${names[id]}`} disabled={i === layout.order.length - 1} onClick={() => { const o = [...layout.order]; [o[i + 1], o[i]] = [o[i], o[i + 1]]; onChange({...layout, order: o}); }}>↓</Button>
          </li>))}
      </ol>
    </Dialog>
  );
}
CustomiseDialog.propTypes = {open: PropTypes.bool.isRequired, layout: PropTypes.object.isRequired, names: PropTypes.object.isRequired, onChange: PropTypes.func.isRequired, onReset: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired};

// ``load()`` resolves to {glance, recent, attention, panels}; each is optional. ``start`` and ``learn`` are static. ``empty`` holds the module's words for an empty band.
export default function HomePage({moduleId, title, load, start = [], learn = [], empty = {}, refreshKey = 0, attentionFirst = false, actionsInBar = false}) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(null);
  const [layout, setLayout] = useState(() => readLayout(moduleId));
  const [customising, setCustomising] = useState(false);
  useEffect(() => {
    const open = (event) => { if (!event?.detail?.moduleId || event.detail.moduleId === moduleId) setCustomising(true); };
    window.addEventListener(HOME_CUSTOMISE_EVENT, open);
    return () => window.removeEventListener(HOME_CUSTOMISE_EVENT, open);
  }, [moduleId]);
  const changeLayout = (next) => { setLayout(next); writeLayout(moduleId, next); };
  const resetLayout = () => { setLayout(null); writeLayout(moduleId, null); };
  useEffect(() => {
    let live = true;
    setFailed(null);
    Promise.resolve().then(load).then((answer) => { if (live) setData(answer || {}); })
      .catch((error) => { if (live) { setFailed(error?.response?.data?.errormsg || error?.message || gettext('The figures could not be read.')); setData({}); } });
    return () => { live = false; };
  }, [load, refreshKey]);

  const glance = data?.glance || [];
  const recent = data?.recent || [];
  const attention = data?.attention || [];
  const panels = data?.panels || [];
  const firstRun = data !== null && recent.length === 0 && !glance.some((g) => !g.unknown && Number(g.value) > 0);
  // actionsInBar: the module puts its shortcuts and Customise in the tabbed icon bar, so the work area holds content only.
  const startBand = actionsInBar ? null : (
    <Band key="start" title={gettext('Start something')}>
      {start.length ? <Tiles items={start} /> : <Empty text={empty.start || gettext('Nothing to start here yet.')} />}
    </Band>);
  const learnBand = learn.length ? <Band key="learn" title={gettext('Learn')}><Learn items={learn} /></Band> : null;
  const glanceBand = (
    <Band key="glance" title={data === null ? gettext('At a glance') : (empty.glanceTitle || gettext('At a glance'))}>
      {data === null ? <div role="status">{gettext('Loading…')}</div>
        : glance.length ? <Glance items={glance} /> : <Empty text={empty.glance || gettext('Figures appear here once there is something to count.')} />}
    </Band>);
  const attentionBand = (
    <Band key="a" title={gettext('Needs attention')}>
      {data === null ? <div role="status">{gettext('Loading…')}</div>
        : attention.length ? <Rows items={attention} kind={gettext('Needs attention')} />
          : <Empty text={empty.attention || gettext('Nothing needs your attention. Items that do will appear here, worst first.')} />}
    </Band>);
  const recentBand = (
    <Band key="c" title={gettext('Continue where you left off')}>
      {data === null ? <div role="status">{gettext('Loading…')}</div>
        : recent.length ? <Rows items={recent} kind={gettext('Continue where you left off')} />
          : <Empty text={empty.recent || gettext('No recent work yet. What you open here will appear so you can pick it up again.')} />}
    </Band>);
  const listBand = (
    <Box key="lists" sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '24px', marginBottom: '20px'}}>
      {attentionFirst ? [attentionBand, recentBand] : [recentBand, attentionBand]}
    </Box>);
  const panelBand = panels.length ? <Band key="panels" title={empty.panelsTitle || title}><Panels items={panels} /></Band> : null;
  const byId = {glance: glanceBand, lists: listBand, start: startBand, panels: panelBand, learn: learnBand};
  const defaultOrder = firstRun ? ['start', 'learn', 'glance', 'lists', 'panels'] : ['glance', 'lists', 'start', 'panels', 'learn'];
  const effective = layout || {order: defaultOrder, hidden: []};
  const ordered = effective.order.filter((id) => !effective.hidden.includes(id)).map((id) => byId[id]);
  const names = {glance: gettext('At a glance'), lists: gettext('Needs attention and where you left off'), start: gettext('Start something'), panels: empty.panelsTitle || title, learn: gettext('Learn')};
  return (
    <Box sx={{padding: '16px 20px', overflow: 'auto', height: '100%'}} data-testid={`module-home-${moduleId}`} aria-label={`${title} ${gettext('Home')}`} role="region">
      <Stack sx={{gap: 0}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', margin: '0 0 12px'}}>
          <h2 style={{margin: 0, fontSize: '0.9375rem', fontWeight: 700}}>{gettext('Home')}</h2>
          {actionsInBar ? null : <Button aria-label={gettext('Customise this Home')} onClick={() => setCustomising(true)}>{gettext('Customise')}</Button>}
        </div>
        <CustomiseDialog open={customising} layout={layout || {order: defaultOrder, hidden: []}} names={names} onChange={changeLayout} onReset={resetLayout} onClose={() => setCustomising(false)} />
        {failed ? <div role="alert" style={{marginBottom: 12}}>{failed}</div> : null}
        {ordered.filter(Boolean)}
      </Stack>
    </Box>
  );
}

HomePage.propTypes = {moduleId: PropTypes.string.isRequired, title: PropTypes.string.isRequired, load: PropTypes.func.isRequired, start: PropTypes.array, learn: PropTypes.array, empty: PropTypes.object,
  refreshKey: PropTypes.number, attentionFirst: PropTypes.bool};
