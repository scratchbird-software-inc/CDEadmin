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
import {Box} from '../primitives/Layout';
import ButtonBase from './PlainButton';
import gettext from 'sources/gettext';
import {StatusMark} from '../status/StatusMark';
import {tileTitle} from './tileContract';
import {allowsActions, allowsEditing} from './modes';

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
    border: '1px solid var(--sr-border-subtle)', borderRadius: 1.5, px: 1.5, py: 1,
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
  return <Band title={gettext('You')} asOf={view.as_of}>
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
  const health = data.health || 'unknown';          // the colour word is the host's
  return <>
    <Band title={gettext('Connections at a glance')} asOf={view.as_of}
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
              borderBottom: '1px solid var(--sr-border-subtle)',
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

// The status vocabulary's own states; a collection Studio may not read is a warning, not a success.
const HEALTH_MARKS = {ok: 'ok', failed: 'failed', permission_limited: 'warning', stale: 'stale', unknown: 'unknown'};

function healthLabel(status) {
  return {ok: gettext('Reporting'), failed: gettext('Failed'), permission_limited: gettext('Permission limited'),
    stale: gettext('Stale'), unknown: gettext('Unknown')}[status] || status;
}

function DatabaseHealthBand({view}) {
  const data = view.data || {};
  const rows = data.rows || [];
  return <Band title={gettext('Database health')} asOf={view.as_of} stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : <>
      <Box sx={{display: 'flex', gap: 1.5, flexWrap: 'wrap'}}>
        <Figure value={data.monitored} label={gettext('Collections')} />
        {Object.entries(data.counts || {}).filter(([, count]) => count > 0).map(([status, count]) =>
          <Figure key={status} value={count} label={healthLabel(status)} />)}
      </Box>
      {rows.length > 0 && <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}} data-cdeadmin-qa-key="database-health">
        {rows.map((row) => <Box component="li" key={`${row.server_id}:${row.database || ''}`} sx={{
          display: 'flex', alignItems: 'center', gap: 1.25, py: 0.5, borderBottom: '1px solid var(--sr-border-subtle)'}}>
          <StatusMark state={HEALTH_MARKS[row.status] || 'unknown'} />
          <Box component="span">{[row.name, row.database].filter(Boolean).join(' / ')}</Box>
          <Box component="span" sx={{color: 'text.secondary', fontSize: '0.8rem'}}>
            {[row.engine, healthLabel(row.status),
              row.findings === null || row.findings === undefined ? null : gettext('%s findings', row.findings)].filter(Boolean).join(' · ')}
          </Box>
          <Box component="span" sx={{marginLeft: 'auto', color: 'text.secondary', fontSize: '0.8rem'}}>
            {row.observed_at ? formatAsOf(row.observed_at) : gettext('never')}</Box>
        </Box>)}
      </Box>}
    </>}
  </Band>;
}
DatabaseHealthBand.propTypes = {view: PropTypes.object.isRequired};

function QuickStartsBand({view, onAction, enabled}) {
  const actions = view.data?.actions || [];
  return <Band title={gettext('Start something')}>
    <Box sx={{display: 'flex', gap: 1.25, flexWrap: 'wrap'}}>
      {actions.map((action) => (
        <ButtonBase key={action.id} disabled={!enabled}
          data-cdeadmin-qa-key={`quick-start-${action.id}`}
          onClick={() => onAction?.('quick_start', action.id)}
          sx={{
            border: '1px solid var(--sr-border-subtle)', borderRadius: 1.5, px: 1.5, py: 1,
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

function WorkGroup({title, entries, onAction, enabled}) {
  if (entries.length === 0) return null;
  return <Box sx={{mb: 1}} data-cdeadmin-qa-key={`my-work-${title}`}>
    <Box sx={{fontSize: 12, color: 'text.secondary', mb: 0.4}}>{title}</Box>
    <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}}>
      {entries.map((entry, index) => (
        <Box component="li" key={`${entry.kind}-${entry.connection_id || index}`} sx={{py: 0.3}}>
          {entry.connection_id && enabled && onAction
            ? <button type="button" data-cdeadmin-qa-key="my-work-connection"
              style={{background: 'none', border: 0, padding: 0, color: 'inherit',
                font: 'inherit', cursor: 'pointer', textAlign: 'left'}}
              onClick={() => onAction('open_connection', entry.connection_id)}>
              {entry.title}
            </button>
            : entry.title}
          {entry.engine ? <Box component="span" sx={{color: 'text.secondary', ml: 1, fontSize: 12}}>
            {entry.engine}</Box> : null}
        </Box>
      ))}
    </Box>
  </Box>;
}
WorkGroup.propTypes = {
  title: PropTypes.string.isRequired, entries: PropTypes.array.isRequired,
  onAction: PropTypes.func, enabled: PropTypes.bool,
};

function MyWorkBand({view, onAction, enabled}) {
  const recent = view.data?.recent || [];
  const favourites = recent.filter((entry) => entry.kind === 'favourite_connection');
  const used = recent.filter((entry) => entry.kind === 'recent_connection');
  const other = recent.filter((entry) => !['favourite_connection', 'recent_connection'].includes(entry.kind));
  return <Band title={gettext('My work')} asOf={view.as_of}
    stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : (
      recent.length === 0
        ? <Box sx={{color: 'text.secondary'}}>{gettext('Nothing recent yet.')}</Box>
        : <>
          <WorkGroup title={gettext('Favourites')} entries={favourites}
            onAction={onAction} enabled={enabled} />
          <WorkGroup title={gettext('Recently used')} entries={used}
            onAction={onAction} enabled={enabled} />
          <WorkGroup title={gettext('Other')} entries={other}
            onAction={onAction} enabled={enabled} />
        </>
    )}
  </Band>;
}
MyWorkBand.propTypes = {
  view: PropTypes.object.isRequired, onAction: PropTypes.func,
  enabled: PropTypes.bool,
};

const SEVERITY_STATE = {critical: 'failed', high: 'failed', medium: 'warning', low: 'unknown', warning: 'warning', info: 'unknown'};
const SEVERITY_WORDS = {
  critical: () => gettext('worst: critical'), high: () => gettext('worst: high'), medium: () => gettext('worst: medium'), low: () => gettext('worst: low'),
};

function AttentionBand({view, enabled, onAcknowledge, onOpen, onMarkSeen}) {
  const data = view.data || {};
  const items = data.items || [];
  const summary = data.summary || {};
  return <Band title={gettext('Needs attention')} asOf={view.as_of} stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : view.locked ? (
      <Box data-cdeadmin-qa-key="attention-status">
        <StatusMark state={SEVERITY_STATE[summary.worst] || 'ok'} kind="host" />
        {' '}{summary.open > 0
          ? gettext('%s need attention', summary.open) : gettext('Nothing needs attention')}
      </Box>
    ) : items.length === 0 ? (
      <Box sx={{color: 'text.secondary'}} data-cdeadmin-qa-key="attention-empty">
        {gettext('Nothing needs attention.')}
      </Box>
    ) : (
      <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0}} data-cdeadmin-qa-key="attention-feed">
        {enabled && onMarkSeen && items.some((i) => !i.seen && !i.cleared_at) && <Box component="li" sx={{textAlign: 'right'}}>
          <ButtonBase data-cdeadmin-qa-key="attention-mark-seen" onClick={() => onMarkSeen()}
            sx={{fontSize: '0.8rem', textDecoration: 'underline'}}>{gettext('Mark all read')}</ButtonBase></Box>}
        {items.map((item) => {
          const cleared = Boolean(item.cleared_at);
          return <Box component="li" key={item.id} data-cdeadmin-qa-key="attention-item"
            data-cleared={cleared ? 'true' : 'false'} sx={{
              display: 'flex', alignItems: 'center', gap: 1.25, py: 0.5,
              borderBottom: '1px solid var(--sr-border-subtle)', opacity: cleared || item.acknowledged ? 0.6 : 1,
            }}>
            <StatusMark state={cleared ? 'ok' : (SEVERITY_STATE[item.severity] || 'unknown')} kind="host" />
            <Box component="span" sx={{fontWeight: item.seen ? 400 : 700}}>
              {cleared ? (item.clear_message || gettext('Cleared')) : item.message}
            </Box>
            <Box component="span" sx={{color: 'text.secondary', fontSize: '0.8rem'}}>
              {[item.source, cleared ? gettext('cleared') : null,
                item.acknowledged ? gettext('acknowledged') : null].filter(Boolean).join(' · ')}
            </Box>
            <Box component="span" sx={{marginLeft: 'auto', display: 'flex', gap: 1, alignItems: 'center'}}>
              <Box component="span" sx={{color: 'text.secondary', fontSize: '0.8rem'}}>
                {formatAsOf(cleared ? item.cleared_at : item.at)}
              </Box>
              {enabled && item.action && !cleared && (
                <ButtonBase data-cdeadmin-qa-key="attention-open" onClick={() => onOpen?.(item)}
                  sx={{fontSize: '0.8rem', textDecoration: 'underline'}}>{gettext('Open')}</ButtonBase>)}
              {enabled && !cleared && !item.acknowledged && (
                <ButtonBase data-cdeadmin-qa-key="attention-acknowledge"
                  onClick={() => onAcknowledge?.(item.id)}
                  sx={{fontSize: '0.8rem', textDecoration: 'underline'}}>{gettext('Acknowledge')}</ButtonBase>)}
            </Box>
          </Box>;
        })}
      </Box>
    )}
  </Band>;
}
AttentionBand.propTypes = {
  view: PropTypes.object.isRequired, enabled: PropTypes.bool,
  onAcknowledge: PropTypes.func, onOpen: PropTypes.func, onMarkSeen: PropTypes.func,
};

// A tile whose source is not built yet says what it waits on; it is never drawn as zero.
function WaitingBand({view}) {
  return <Band title={tileTitle(view.id)} asOf={view.as_of} stale={view.state === 'stale'}>
    {view.state === 'loading' ? null : <Unavailable view={view} />}
  </Band>;
}
WaitingBand.propTypes = {view: PropTypes.object.isRequired};

// The Project Manager's incident record: how many are open and the worst severity (the title of an incident is never on this tile while locked).
function IncidentsBand({view, onAction, enabled}) {
  const data = view.data || {};
  const items = data.items || [];
  const follow = data.follow_ups || {};
  return <Band title={tileTitle('incidents')} asOf={view.as_of} stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : (
      <Box data-cdeadmin-qa-key="incidents-tile">
        <Box sx={{fontWeight: 600}}>{data.open
          ? <>{data.open} {gettext('open')}{data.worst ? <> · {SEVERITY_WORDS[data.worst] ? SEVERITY_WORDS[data.worst]() : data.worst}</> : null}</>
          : gettext('No open incidents')}</Box>
        {(follow.overdue || follow.due_soon) ? <Box sx={{color: 'text.secondary', fontSize: '0.85rem'}}>
          {follow.overdue ? `${follow.overdue} ${gettext('follow-ups overdue')}` : ''}{follow.overdue && follow.due_soon ? ' · ' : ''}{follow.due_soon ? `${follow.due_soon} ${gettext('due soon')}` : ''}
        </Box> : null}
        {!view.locked && items.length > 0 && <Box component="ul" sx={{listStyle: 'none', p: 0, m: 0, mt: 0.5}}>
          {items.slice(0, 5).map((item) => <Box component="li" key={item.id} sx={{display: 'flex', gap: 1, py: 0.25}}>
            <StatusMark state={SEVERITY_STATE[item.severity] || 'unknown'} kind="host" /><Box component="span">{item.title}</Box>
          </Box>)}
        </Box>}
        {enabled && !view.locked && <ButtonBase data-cdeadmin-qa-key="incidents-open" onClick={() => onAction?.('open_module', 'project-manager')}
          sx={{fontSize: '0.8rem', textDecoration: 'underline'}}>{gettext('Open the Project Manager')}</ButtonBase>}
      </Box>)}
  </Band>;
}
IncidentsBand.propTypes = {view: PropTypes.object.isRequired, onAction: PropTypes.func, enabled: PropTypes.bool};

// Whether someone is on call: while locked only "covered" or "not covered", never who.
function OnCallBand({view}) {
  const data = view.data || {};
  return <Band title={tileTitle('on_call')} asOf={view.as_of} stale={view.state === 'stale'}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : view.locked ? (
      <Box data-cdeadmin-qa-key="on-call-tile">{data.covered ? gettext('Someone is on call') : gettext('Nobody is on call')}</Box>
    ) : (
      <Box data-cdeadmin-qa-key="on-call-tile">
        <Box sx={{fontWeight: 600}}>{data.person ? `${data.person}${data.until ? ` · ${gettext('until')} ${formatAsOf(data.until)}` : ''}` : gettext('Nobody is on call')}</Box>
        {data.next && <Box sx={{color: 'text.secondary', fontSize: '0.85rem'}}>{gettext('Next')}: {data.next.person} · {formatAsOf(data.next.starts_at)}</Box>}
      </Box>)}
  </Band>;
}
OnCallBand.propTypes = {view: PropTypes.object.isRequired};

// Decision 5: until an administrator registers a master the tile says so, and how.
function OrganisationBand({view}) {
  const data = view.data || {};
  return <Band title={gettext('Organisation')} asOf={view.as_of}>
    {view.state === 'unavailable' ? <Unavailable view={view} /> : view.locked ? (
      <Box sx={{color: 'text.secondary'}}>{gettext('No master registered')}</Box>
    ) : (
      <Box data-cdeadmin-qa-key="organisation-empty">
        <Box>{gettext('No master registered')}</Box>
        <Box sx={{color: 'text.secondary', fontSize: '0.85rem'}}>{data.how}</Box>
      </Box>
    )}
  </Band>;
}
OrganisationBand.propTypes = {view: PropTypes.object.isRequired};

// The page. `view` is what the host decided to show in this mode (web/pgadmin/cdeadmin/user_dashboard/view.py):
// the tiles to draw, in the user's order, each already reduced to what its locked setting allows and each in one
// of the states loading, ok, stale or unavailable. The page decides nothing about which tiles appear, in what
// order, what they may show while locked, whether a value is stale, or how often to ask again: it draws the
// answer. `unreachable` says the host could not be asked at all.
export default function UserDashboard({
  view = null, mode = 'open', unreachable = false, onAction, onUnlockRequest, onCustomise,
  onAcknowledge, onMarkSeen,
}) {
  const locked = mode === 'locked';
  const resting = mode === 'resting';
  const tiles = view?.tiles || [];
  const actionsEnabled = allowsActions(mode);

  const draw = (tile) => {
    switch (tile.id) {
    case 'session': return <SessionBand key={tile.id} view={tile} />;
    case 'connections': return <ConnectionsBand key={tile.id} view={tile} large={locked || resting} />;
    case 'database_health': return <DatabaseHealthBand key={tile.id} view={tile} />;
    case 'attention': return <AttentionBand key={tile.id} view={tile} enabled={actionsEnabled}
      onAcknowledge={onAcknowledge} onMarkSeen={onMarkSeen} onOpen={(item) => onAction?.('open_attention_item', item)} />;
    case 'quick_starts': return <QuickStartsBand key={tile.id} view={tile}
      onAction={onAction} enabled={actionsEnabled} />;
    case 'my_work': return <MyWorkBand key={tile.id} view={tile} onAction={onAction}
      enabled={actionsEnabled} />;
    case 'incidents': return <IncidentsBand key={tile.id} view={tile} onAction={onAction} enabled={actionsEnabled} />;
    case 'on_call': return <OnCallBand key={tile.id} view={tile} />;
    case 'organisation': return <OrganisationBand key={tile.id} view={tile} />;
    default: return <WaitingBand key={tile.id} view={tile} />;
    }
  };
  const body = <>
    {tiles.map(draw)}
    {!view && !unreachable && <Box sx={{color: 'text.secondary'}}>{gettext('Loading…')}</Box>}
    {!view && unreachable && <Box sx={{color: 'text.secondary'}} data-cdeadmin-qa-key="dashboard-unreachable">
      {gettext('The dashboard could not be reached.')}</Box>}
  </>;

  if (locked) {
    return <Box
      data-cdeadmin-qa-key="user-dashboard" data-mode="locked"
      role="button" tabIndex={0}
      aria-label={gettext('Locked. Click anywhere to unlock.')}
      onClick={() => onUnlockRequest?.()}
      onKeyDown={() => onUnlockRequest?.()}
      sx={{position: 'absolute', inset: 0, overflow: 'auto', px: 5, py: 3.5, cursor: 'pointer', bgcolor: 'var(--sr-surface-page, var(--sr-surface-card))'}}
    >
      {body}
      <Box sx={{textAlign: 'center', color: 'text.secondary', fontSize: '0.8rem', mt: 3}}>
        {gettext('Locked. Click anywhere to unlock.')}
      </Box>
    </Box>;
  }
  if (resting) {
    return <Box data-cdeadmin-qa-key="user-dashboard" data-mode="resting"
      sx={{position: 'absolute', inset: 0, overflow: 'auto', px: 5, py: 3.5, bgcolor: 'var(--sr-surface-page, var(--sr-surface-card))'}}>
      {body}
      <Box sx={{textAlign: 'center', color: 'text.secondary', fontSize: '0.8rem', mt: 3}}
        data-cdeadmin-qa-key="resting-hint">
        {gettext('Click or press a key to return to your work.')}
      </Box>
    </Box>;
  }
  return <Box data-cdeadmin-qa-key="user-dashboard" data-mode={mode}
    sx={{p: 3, maxWidth: 1400}}>
    <Box sx={{display: 'flex', alignItems: 'center', gap: 2, mb: 2}}>
      <Box sx={{fontSize: '1.125rem', fontWeight: 700}}>{gettext('User Dashboard')}</Box>
      {allowsEditing(mode) && onCustomise && (
        <ButtonBase data-cdeadmin-qa-key="customise-dashboard" onClick={onCustomise}
          sx={{fontSize: '0.85rem', textDecoration: 'underline'}}>{gettext('Customise')}</ButtonBase>)}
    </Box>
    {body}
  </Box>;
}

UserDashboard.propTypes = {
  view: PropTypes.object, mode: PropTypes.string, unreachable: PropTypes.bool,
  onAction: PropTypes.func, onUnlockRequest: PropTypes.func, onCustomise: PropTypes.func,
  onAcknowledge: PropTypes.func,
};
