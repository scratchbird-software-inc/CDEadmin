/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


import gettext from 'sources/gettext';

// The features that can be switched on or off (HR-NAG-CTL-04, HR-D30). Passive results are taken as answers and run nothing; event handlers run a command, so they act only when command execution is on (HR-D9).
export const SWITCHES = () => [['active_checks', gettext('Checks')], ['notifications', gettext('Notifications')], ['flap_detection', gettext('Flap detection')],
  ['passive_checks', gettext('Passive results')], ['event_handlers', gettext('Event handlers')]];
