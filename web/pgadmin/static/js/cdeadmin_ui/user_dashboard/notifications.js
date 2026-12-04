/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the tray and desktop notifications say (docs/USER_DASHBOARD.md section 6 and 8).
// Pure functions: they decide, the Electron shell shows.
//
//  * The tray carries the worst open, unacknowledged severity as a colour and the unread
//    count, in every mode.
//  * A desktop notification is raised for warning and critical items only while the
//    window is minimised or the dashboard is locked (otherwise the user is looking at it),
//    never twice for the same item, never for a muted source, and not in quiet hours -
//    except a critical item, which always notifies.
//  * While locked, the wording follows the attention tile's locked view: "full" names the
//    item, "status" says only that something needs attention, and "hidden" says nothing at
//    all (no notification, a neutral tray) because a locked dashboard never shows a value
//    its tile marks hidden, in the window, the tray tooltip or a notification.

import gettext from 'sources/gettext';

const RANK = {info: 0, warning: 1, critical: 2};
const NOTIFYING_MODES = ['minimised', 'locked'];

export function isOpenItem(item) {
  return !item.cleared_at && !item.acknowledged;
}

function minutes(clock) {
  const [hours, mins] = clock.split(':').map(Number);
  return hours * 60 + mins;
}

// Quiet hours may wrap past midnight (22:00 to 07:00).
export function inQuietHours(quiet, now) {
  if (!quiet?.enabled) return false;
  const start = minutes(quiet.start);
  const end = minutes(quiet.end);
  const current = now.getHours() * 60 + now.getMinutes();
  if (start === end) return false;
  return start < end ? current >= start && current < end : current >= start || current < end;
}

// The tray: {worst, unread, tooltip}. `view` is the attention tile's locked view when the
// dashboard is locked, otherwise 'full'.
export function trayStatus(summary, {view = 'full'} = {}) {
  if (view === 'hidden') return {worst: null, unread: 0, tooltip: gettext('Robin')};
  const worst = summary?.worst || null;
  const unread = summary?.unread || 0;
  let tooltip = gettext('Robin');
  if (summary?.open > 0) {
    tooltip = view === 'status'
      ? gettext('Robin: something needs attention')
      : gettext('Robin: %s need attention', summary.open);
  }
  return {worst, unread, tooltip};
}

// The notifications to raise now, and the set of item ids already dealt with.
//   items      the feed's items
//   announced  ids already notified or deliberately dropped (a Set)
//   mode       open, resting, locked or minimised
//   view       the attention tile's locked view (used in the locked mode)
//   alerts     {quiet_hours, muted_sources}
export function notificationPlan({items, announced = new Set(), mode, view = 'status', alerts = {}, now = new Date()}) {
  const next = new Set(announced);
  const fresh = items.filter((item) => isOpenItem(item) && !next.has(item.id)
    && RANK[item.severity] >= RANK.warning);
  if (!NOTIFYING_MODES.includes(mode)) return {notifications: [], announced: next};
  fresh.forEach((item) => next.add(item.id));       // everything seen here is dealt with, sent or not
  const quiet = inQuietHours(alerts.quiet_hours, now);
  const muted = new Set(alerts.muted_sources || []);
  const due = fresh.filter((item) => !muted.has(item.source)
    && (item.severity === 'critical' || !quiet));
  const effective = mode === 'locked' ? view : 'full';
  if (effective === 'hidden' || due.length === 0) return {notifications: [], announced: next};
  const worst = due.reduce((top, item) => (RANK[item.severity] > RANK[top] ? item.severity : top), 'warning');
  if (effective === 'status') {
    return {notifications: [{severity: worst, title: gettext('Robin'),
      body: due.length === 1 ? gettext('Something needs attention') : gettext('%s things need attention', due.length)}],
    announced: next};
  }
  if (due.length > 3) {
    return {notifications: [{severity: worst, title: gettext('Robin'),
      body: gettext('%s things need attention', due.length)}], announced: next};
  }
  return {notifications: due.map((item) => ({severity: item.severity, title: gettext('Robin'), body: item.message})),
    announced: next};
}
