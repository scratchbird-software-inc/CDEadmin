/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

export {default as UserDashboard} from './UserDashboard';
export {default as UserDashboardHost} from './UserDashboardHost';
export {UserDashboardClient} from './userDashboardClient';
export {
  MODES, REFRESH_FACTOR, allowsActions, allowsEditing, isMode, reduceMode,
  refreshSeconds, showsChrome, startMode,
} from './modes';
export {
  LOCKED_VIEWS, SCOPES, STANDARD_TILES, connectionsHealth, tileById, tileView,
  validateTile, visibleTiles,
} from './tileContract';
export {default as CustomiseDashboard} from './CustomiseDashboard';
export {
  defaultLayout, moveTile, normaliseLayout, orderedTiles, sameLayout, setHidden,
  setLockedView, setMuted, setQuietHours,
} from './layout';
export {inQuietHours, notificationPlan, trayStatus} from './notifications';
export {desktopAttention, useAttentionBridge} from './attentionBridge';
