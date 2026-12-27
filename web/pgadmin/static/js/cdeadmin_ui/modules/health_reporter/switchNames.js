/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


import gettext from 'sources/gettext';

// The features that can be switched on or off (HR-NAG-CTL-04, HR-D30). Event handlers and the passive listener are outward effects and are not here.
export const SWITCHES = () => [['active_checks', gettext('Checks')], ['notifications', gettext('Notifications')], ['flap_detection', gettext('Flap detection')]];
