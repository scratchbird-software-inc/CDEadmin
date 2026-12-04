/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The user dashboard page (docs/USER_DASHBOARD.md; mockup
// docs/en_US/design_assets/user_dashboard/01-open.html and 02-locked.html).
//
// It draws what the tile contract returns and nothing else: it holds no data of
// its own, reads nothing, and takes the answer, the mode and what the user may
// see as props. Every tile shows "as of" and, when its source is unreachable,
// the last value marked stale rather than zero.

import PropTypes from 'prop-types';
import {Box, ButtonBase} from '@mui/material';
import gettext from 'sources/gettext';
import {StatusMark} from '../status/StatusMark';
import {STANDARD_TILES, tileView} from './tileContract';
import {allowsActions} from './modes';

export function formatAsOf(iso) {
  const when = iso ? new Date(iso) : null;
  if (!when || Number.isNaN(when.getTime())) return '';
  return when.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
}

export function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '';
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours ? `${hours} h ${minutes} m` : `${minutes} m`;
}

const band = {mb: 2.5};
const bandTitle = {
  fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.06em',
  textTransform: 'uppercase', color: 'text.secondary', mb: 0.75,
};

function Band({title, asOf, stale, children}) {
  return <Box component="section" sx={band}>
    <Box sx={{display: 'flex', alignItems: 'baseline', gap: 1}}>
      <Box sx={bandTitle}>{title}</Box>
      {asOf && <Box sx={{fontSize: '0.72rem', color: 'text.secondary'}}>
        {gettext('as of')} {formatAsOf(asOf)}
      </Box>}
      {stale && <StatusMark state="stale" />}
    </Box>
    {children}
  </Box>;
}
Band.propTypes = {
  title: PropTypes.node, asOf: PropTypes.string, stale: PropTypes.bool,
  children: PropTypes.node,
};

function Figure({value, label, state, note}) {
  return <Box sx={{
    border: 1, borderColor: 'divider', borderRadius: 1.5, px: 1.5, py: 1,
    minWidth: 110, bgcolor: 'background.paper',
  }}>
    <Box sx={{fontSize: '1.7rem', fontWeight: 700, lineHeight: 1.1}}
      data-cdeadmin-qa-key={`figure-${label}`}>{value}</Box>
    <Box sx={{fontSize: '0.78rem', color: 'text.secondary'}}>{label}</Box>
    {state && <Box sx={{mt: 0.5}}><StatusMark state={state} /></Box>}
    {note && <Box sx={{mt: 0.5}}><StatusMark state="unknown" detail={note} /></Box>}
  </Box>;
}
Figure.propTypes = {
  value: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
  label: PropTypes.node, state: PropTypes.string, note: PropTypes.node,
};

function Unavailable({view}) {
  return <Box sx={{color: 'text.secondary', fontSize: '0.875rem'}}
    data-cdeadmin-qa-key="tile-unavailable">
    <StatusMark state="unknown" detail={gettext('not available')} />
    {' '}{view.reason}
  </Box>;
}
Unavailable.propTypes = {view: PropTypes.object.isRequired};

function SessionBand({view}) {
  const data = view.data || {};
  return <Band title={gettext('You')} asOf={view.asOf}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : (
      <Box sx={{display: 'flex', gap: 1.5, flexWrap: 'wrap'}}>
        <Figure value={data.name || '—'} label={gettext('Signed in')} />
        <Figure value={formatDuration(data.session_seconds) || '—'}
          label={gettext('This session')} />
        <Figure value={formatAsOf(data.last_sign_in) || '—'}
          label={gettext('Last sign-in')} />
      </Box>
    )}
  </Band>;
}
SessionBand.propTypes = {view: PropTypes.object.isRequired};

function ConnectionsBand({view, large}) {
  const data = view.data || {};
  // Until the session layer has reported anything nobody knows which connections
  // have a session open, so these three are not known, not zero.
  const tracked = data.sessions_reported !== false;
  const untracked = tracked ? undefined : gettext('not tracked yet');
  const health = data.health || (view.state === 'ok' || view.state === 'stale'
    ? (data.needs_attention > 0 ? 'warning' : 'ok') : 'unknown');
  return <>
    <Band title={gettext('Connections at a glance')} asOf={view.asOf}
      stale={view.state === 'stale'}>
      {view.state === 'unavailable' ? <Unavailable view={view} /> : (
        <Box sx={{display: 'flex', gap: 1.5, flexWrap: 'wrap', zoom: large ? 1.35 : 1}}>
          <Figure value={data.defined} label={gettext('Connections')} />
          <Figure value={tracked ? data.connected : '—'} label={gettext('Connected')}
            state={view.locked ? health : undefined} note={untracked} />
          <Figure value={tracked ? data.dropped : '—'} label={gettext('Dropped')} note={untracked} />
          <Figure value={tracked ? data.failed : '—'} label={gettext('Failed')} note={untracked} />
          <Figure value={data.needs_verification}
            label={gettext('Need verification')} />
          <Figure value={data.engines_in_use} label={gettext('Engines in use')} />
        </Box>
      )}
    </Band>
    {!view.locked && (data.items || []).length > 0 && (
      <Band title={gettext('Needs attention')}>
        <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}}
          data-cdeadmin-qa-key="attention-items">
          {data.items.map((item) => (
            <Box component="li" key={item.id} sx={{
              display: 'flex', alignItems: 'center', gap: 1.25, py: 0.5,
              borderBottom: 1, borderColor: 'divider',
            }}>
              <StatusMark state={item.severity === 'critical' ? 'failed' : 'warning'}
                kind="host" />
              <Box component="span">{item.message}</Box>
              <Box component="span" sx={{color: 'text.secondary', fontSize: '0.8rem'}}>
                {[item.engine, item.environment_tag,
                  item.reconnecting ? gettext('reconnecting') : null,
                  item.last_error].filter(Boolean).join(' · ')}
              </Box>
              <Box component="span" sx={{
                marginLeft: 'auto', color: 'text.secondary', fontSize: '0.8rem',
              }}>{formatAsOf(item.since)}</Box>
            </Box>
          ))}
        </Box>
      </Band>
    )}
  </>;
}
ConnectionsBand.propTypes = {
  view: PropTypes.object.isRequired, large: PropTypes.bool,
};

function QuickStartsBand({view, onAction, enabled}) {
  const actions = view.data?.actions || [];
  return <Band title={gettext('Start something')}>
    <Box sx={{display: 'flex', gap: 1.25, flexWrap: 'wrap'}}>
      {actions.map((action) => (
        <ButtonBase key={action.id} disabled={!enabled}
          data-cdeadmin-qa-key={`quick-start-${action.id}`}
          onClick={() => onAction?.('quick_start', action.id)}
          sx={{
            border: 1, borderColor: 'divider', borderRadius: 1.5, px: 1.5, py: 1,
            textAlign: 'left', flexDirection: 'column', alignItems: 'flex-start',
            minWidth: 170, bgcolor: 'background.paper',
          }}>
          <Box sx={{fontWeight: 600}}>{gettext(action.title)}</Box>
          <Box sx={{fontSize: '0.78rem', color: 'text.secondary'}}>
            {gettext(action.detail)}
          </Box>
        </ButtonBase>
      ))}
    </Box>
  </Band>;
}
QuickStartsBand.propTypes = {
  view: PropTypes.object.isRequired, onAction: PropTypes.func,
  enabled: PropTypes.bool,
};

function MyWorkBand({view}) {
  const recent = view.data?.recent || [];
  return <Band title={gettext('My work')} asOf={view.asOf}
    stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : (
      recent.length === 0
        ? <Box sx={{color: 'text.secondary'}}>{gettext('Nothing recent yet.')}</Box>
        : <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}}>
          {recent.map((entry, index) => (
            <Box component="li" key={`${entry.kind}-${index}`} sx={{py: 0.4}}>
              {entry.title}
            </Box>
          ))}
        </Box>
    )}
  </Band>;
}
MyWorkBand.propTypes = {view: PropTypes.object.isRequired};

// The page. `payload` is the server's answer ({tiles: {...}}), or null before the
// first answer. `lastGood` maps a tile id to its last ok payload.
export default function UserDashboard({
  payload = null, mode = 'open', permissions = [], lockedOverride = {},
  lastGood = {}, onAction, onUnlockRequest,
}) {
  const locked = mode === 'locked';
  const resting = mode === 'resting';
  const byId = {};
  STANDARD_TILES.forEach((tile) => {
    const view = tileView(tile, payload?.tiles?.[tile.id], {
      mode, permissions, lockedOverride, lastGood: lastGood[tile.id] || null,
    });
    if (view) byId[tile.id] = view;
  });
  const actionsEnabled = allowsActions(mode);

  const body = <>
    {byId.session && <SessionBand view={byId.session} />}
    {byId.connections && <ConnectionsBand view={byId.connections} large={locked || resting} />}
    {byId.quick_starts && <QuickStartsBand view={byId.quick_starts}
      onAction={onAction} enabled={actionsEnabled} />}
    {byId.my_work && <MyWorkBand view={byId.my_work} />}
    {!payload && <Box sx={{color: 'text.secondary'}}>{gettext('Loading…')}</Box>}
  </>;

  if (locked) {
    return <Box
      data-cdeadmin-qa-key="user-dashboard" data-mode="locked"
      role="button" tabIndex={0}
      aria-label={gettext('Locked. Click anywhere to unlock.')}
      onClick={() => onUnlockRequest?.()}
      onKeyDown={() => onUnlockRequest?.()}
      sx={{position: 'absolute', inset: 0, overflow: 'auto', px: 5, py: 3.5, cursor: 'pointer', bgcolor: 'background.default'}}
    >
      {body}
      <Box sx={{textAlign: 'center', color: 'text.secondary', fontSize: '0.8rem', mt: 3}}>
        {gettext('Locked. Click anywhere to unlock.')}
      </Box>
    </Box>;
  }
  if (resting) {
    return <Box data-cdeadmin-qa-key="user-dashboard" data-mode="resting"
      sx={{position: 'absolute', inset: 0, overflow: 'auto', px: 5, py: 3.5, bgcolor: 'background.default'}}>
      {body}
      <Box sx={{textAlign: 'center', color: 'text.secondary', fontSize: '0.8rem', mt: 3}}
        data-cdeadmin-qa-key="resting-hint">
        {gettext('Click or press a key to return to your work.')}
      </Box>
    </Box>;
  }
  return <Box data-cdeadmin-qa-key="user-dashboard" data-mode={mode}
    sx={{p: 3, maxWidth: 1400}}>
    <Box sx={{fontSize: '1.125rem', fontWeight: 700, mb: 2}}>
      {gettext('User Dashboard')}
    </Box>
    {body}
  </Box>;
}

UserDashboard.propTypes = {
  payload: PropTypes.object, mode: PropTypes.string,
  permissions: PropTypes.array, lockedOverride: PropTypes.object,
  lastGood: PropTypes.object, onAction: PropTypes.func,
  onUnlockRequest: PropTypes.func,
};
