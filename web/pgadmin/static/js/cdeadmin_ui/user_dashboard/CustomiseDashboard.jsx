/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Customise (docs/USER_DASHBOARD.md section 10, items 8, 11 and 12): the one place the
// user changes their dashboard. The dashboard itself stays display-only, so this is a
// separate view with an explicit "you are editing" banner and a Save; nothing changes
// until Save. Tiles can be moved, hidden and given a locked view; they cannot be resized.
// A tile the user may not see is listed as "hidden: permission needed" and comes back if
// the permission does.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';
import ButtonBase from './PlainButton';
import gettext from 'sources/gettext';
import {LOCKED_VIEWS, tileTitle} from './tileContract';
import {
  moveTile, sameLayout, setHidden, setLockedView, setMuted, setQuietHours,
} from './layout';

const LOCKED_LABELS = {
  full: () => gettext('Show everything'), status: () => gettext('Status only'),
  hidden: () => gettext('Hide'),
};
// The alert sources the modules write to the feed (alerts.py honours muted_sources for any source).
const ALERT_SOURCES = [
  {id: 'connections', label: () => gettext('Connections')}, {id: 'assets', label: () => gettext('Assets')},
  {id: 'systems', label: () => gettext('Systems')}, {id: 'data_developer', label: () => gettext('Data Developer')},
  {id: 'health_reporter', label: () => gettext('Health Reporter')},
];

const rowSx = {
  display: 'flex', alignItems: 'center', gap: 1.5, py: 0.75,
  borderBottom: '1px solid var(--sr-border-subtle)',
};
const buttonSx = {
  border: '1px solid var(--sr-border-subtle)', borderRadius: 1, px: 1.25, py: 0.4,
  fontSize: '0.85rem', bgcolor: 'background.paper',
};

// `layout` and `catalog` are the host's answer ({layout, catalog}): the user's layout, already completed
// and checked, and the tiles that exist with their default locked view and whether the user may see them.
export default function CustomiseDashboard({
  catalog, layout, onSave, onReset, onClose, journal,
}) {
  const saved = layout;
  const [draft, setDraft] = useState(saved);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  // The activity journal's retention is the person's own setting, saved on its own (it is not part of the layout).
  const [keep, setKeep] = useState(null);                 // {days, maximum}
  const [keepText, setKeepText] = useState('');
  const [keepNote, setKeepNote] = useState(null);
  useEffect(() => {
    if (!journal) return undefined;
    let live = true;
    journal.get().then((answer) => {
      if (live && answer) { setKeep(answer); setKeepText(String(answer.days)); }
    }).catch(() => {});
    return () => { live = false; };
  }, [journal]);
  const saveKeep = async () => {
    setKeepNote(null);
    try {
      const answer = await journal.set(Number(keepText));
      setKeep({...keep, days: answer.days}); setKeepText(String(answer.days));
      setKeepNote({kind: 'status', text: gettext('Saved. Older entries are removed within a day.')});
    } catch (failure) {
      setKeepNote({kind: 'alert', text: failure?.response?.data?.errormsg || failure?.message || gettext('That could not be saved.')});
    }
  };
  const byId = Object.fromEntries(catalog.map((tile) => [tile.id, tile]));
  const dirty = !sameLayout(draft, saved);

  const run = async (work) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (failure) {
      setError(failure?.response?.data?.errormsg || failure?.message || gettext('That could not be saved.'));
    } finally {
      setBusy(false);
    }
  };

  return <Box data-cdeadmin-qa-key="customise-dashboard-view" sx={{p: 3, maxWidth: 900}}>
    <Box role="status" data-cdeadmin-qa-key="customise-banner" sx={{
      border: '1px solid var(--sr-warning)', borderRadius: 1, px: 1.5, py: 1, mb: 2,
      fontSize: '0.9rem',
    }}>
      {gettext('You are editing your dashboard. Nothing changes until you save.')}
    </Box>
    <Box sx={{fontSize: '1.125rem', fontWeight: 700, mb: 1}}>{gettext('Customise dashboard')}</Box>
    <Box sx={{color: 'text.secondary', fontSize: '0.85rem', mb: 1.5}}>
      {gettext('Move, hide or show tiles, and choose what each shows while the dashboard is locked. Tiles cannot be resized.')}
    </Box>
    <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}} data-cdeadmin-qa-key="customise-tiles">
      {draft.order.map((id, index) => {
        const tile = byId[id];
        if (!tile) return null;
        const allowed = tile.permitted !== false;
        const hidden = draft.hidden.includes(id);
        const view = draft.locked[id] || tile.locked;
        return <Box component="li" key={id} sx={rowSx} data-cdeadmin-qa-key={`customise-row-${id}`}
          data-hidden={hidden ? 'true' : 'false'}>
          <Box sx={{flex: 1, opacity: hidden || !allowed ? 0.6 : 1}}>
            {tileTitle(id)}
            {!allowed && <Box component="span" sx={{ml: 1, color: 'text.secondary', fontSize: '0.8rem'}}>
              {gettext('hidden: permission needed')}</Box>}
          </Box>
          <ButtonBase disabled={index === 0} sx={buttonSx} aria-label={gettext('Move up')}
            data-cdeadmin-qa-key={`customise-up-${id}`}
            onClick={() => setDraft(moveTile(draft, id, -1))}>↑</ButtonBase>
          <ButtonBase disabled={index === draft.order.length - 1} sx={buttonSx} aria-label={gettext('Move down')}
            data-cdeadmin-qa-key={`customise-down-${id}`}
            onClick={() => setDraft(moveTile(draft, id, 1))}>↓</ButtonBase>
          <Box component="label" sx={{display: 'flex', alignItems: 'center', gap: 0.5}}>
            <input type="checkbox" checked={!hidden} disabled={!allowed}
              data-cdeadmin-qa-key={`customise-show-${id}`}
              onChange={(event) => setDraft(setHidden(draft, id, !event.target.checked))} />
            {gettext('Show')}
          </Box>
          <Box component="label" sx={{display: 'flex', alignItems: 'center', gap: 0.5}}>
            {gettext('While locked')}
            <select value={view} data-cdeadmin-qa-key={`customise-locked-${id}`}
              onChange={(event) => setDraft(setLockedView(
                draft, id, event.target.value === tile.locked ? null : event.target.value))}>
              {LOCKED_VIEWS.map((option) => <option key={option} value={option}>{LOCKED_LABELS[option]()}</option>)}
            </select>
          </Box>
        </Box>;
      })}
    </Box>

    <Box sx={{fontWeight: 700, mt: 3, mb: 0.5}}>{gettext('Alerts')}</Box>
    <Box sx={rowSx} data-cdeadmin-qa-key="customise-quiet-hours">
      <Box component="label" sx={{display: 'flex', alignItems: 'center', gap: 0.75}}>
        <input type="checkbox" checked={draft.alerts.quiet_hours.enabled}
          data-cdeadmin-qa-key="customise-quiet-enabled"
          onChange={(event) => setDraft(setQuietHours(draft, {enabled: event.target.checked}))} />
        {gettext('Quiet hours (a critical item still notifies)')}
      </Box>
      <input type="time" value={draft.alerts.quiet_hours.start} disabled={!draft.alerts.quiet_hours.enabled}
        data-cdeadmin-qa-key="customise-quiet-start" aria-label={gettext('Quiet hours start')}
        onChange={(event) => event.target.value && setDraft(setQuietHours(draft, {start: event.target.value}))} />
      <input type="time" value={draft.alerts.quiet_hours.end} disabled={!draft.alerts.quiet_hours.enabled}
        data-cdeadmin-qa-key="customise-quiet-end" aria-label={gettext('Quiet hours end')}
        onChange={(event) => event.target.value && setDraft(setQuietHours(draft, {end: event.target.value}))} />
    </Box>
    {ALERT_SOURCES.map((source) => <Box key={source.id} sx={rowSx}>
      <Box component="label" sx={{display: 'flex', alignItems: 'center', gap: 0.75}}>
        <input type="checkbox" checked={draft.alerts.muted_sources.includes(source.id)}
          data-cdeadmin-qa-key={`customise-mute-${source.id}`}
          onChange={(event) => setDraft(setMuted(draft, source.id, event.target.checked))} />
        {gettext('Mute desktop notifications from %s', source.label())}
      </Box>
    </Box>)}

    {journal && keep && <>
      <Box sx={{fontWeight: 700, mt: 3, mb: 0.5}}>{gettext('Activity journal')}</Box>
      <Box sx={rowSx} data-cdeadmin-qa-key="customise-journal-retention">
        <Box component="label" sx={{display: 'flex', alignItems: 'center', gap: 0.75}}>
          {gettext('Keep my activity journal for (days)')}
          <input type="number" min={1} max={keep.maximum} value={keepText} data-cdeadmin-qa-key="customise-journal-days"
            onChange={(event) => setKeepText(event.target.value)} />
        </Box>
        <ButtonBase sx={buttonSx} disabled={keepText === String(keep.days) || keepText === ''}
          data-cdeadmin-qa-key="customise-journal-save" onClick={saveKeep}>{gettext('Set')}</ButtonBase>
        {keepNote && <Box role={keepNote.kind} data-cdeadmin-qa-key="customise-journal-note"
          sx={{color: keepNote.kind === 'alert' ? 'error.main' : 'text.secondary'}}>{keepNote.text}</Box>}
      </Box>
    </>}

    {error && <Box role="alert" data-cdeadmin-qa-key="customise-error" sx={{color: 'error.main', mt: 1.5}}>{error}</Box>}
    <Box sx={{display: 'flex', gap: 1.5, mt: 2.5}}>
      <ButtonBase sx={{...buttonSx, fontWeight: 700}} disabled={busy || !dirty}
        data-cdeadmin-qa-key="customise-save"
        onClick={() => run(async () => { await onSave(draft); onClose(); })}>{gettext('Save')}</ButtonBase>
      <ButtonBase sx={buttonSx} disabled={busy} data-cdeadmin-qa-key="customise-cancel"
        onClick={() => onClose()}>{gettext('Cancel')}</ButtonBase>
      <ButtonBase sx={{...buttonSx, marginLeft: 'auto'}} disabled={busy}
        data-cdeadmin-qa-key="customise-reset"
        onClick={() => run(async () => { await onReset(); onClose(); })}>{gettext('Reset to the standard dashboard')}</ButtonBase>
    </Box>
  </Box>;
}

CustomiseDashboard.propTypes = {
  catalog: PropTypes.array.isRequired, layout: PropTypes.object.isRequired,
  onSave: PropTypes.func.isRequired, onReset: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, journal: PropTypes.shape({get: PropTypes.func, set: PropTypes.func}),
};
