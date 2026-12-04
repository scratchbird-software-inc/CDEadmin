/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the page knows about a tile: its name. The tile contract itself (scope, source, what it shows
// while locked, its refresh cost, permission) and every rule about what a tile shows in a mode (absent,
// loading, ok, stale or unavailable; the locked "status" views; the tray colour) are decided in the host
// (web/pgadmin/cdeadmin/user_dashboard/tiles.py, docs/ENGINEERING_CONSTRAINTS.md EC-3). The page draws
// the answer it is given.

import gettext from 'sources/gettext';

export const LOCKED_VIEWS = Object.freeze(['full', 'status', 'hidden']);

const TITLES = {
  session: () => gettext('You'),
  connections: () => gettext('Connections'),
  attention: () => gettext('Needs attention'),
  running_now: () => gettext('Running now'),
  database_health: () => gettext('Database health'),
  machines: () => gettext('Machines and processes'),
  my_work: () => gettext('My work'),
  on_call: () => gettext('On call and due soon'),
  incidents: () => gettext('Open incidents'),
  change_in_flight: () => gettext('Change in flight'),
  quick_starts: () => gettext('Start something'),
  organisation: () => gettext('Organisation'),
};

// The words for a tile, in the user's language; an id the page has no words for is shown as it is.
export function tileTitle(id) {
  return TITLES[id] ? TITLES[id]() : id;
}
