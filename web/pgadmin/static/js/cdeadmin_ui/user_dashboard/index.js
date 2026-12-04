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
  MODES, allowsActions, allowsEditing, isMode, reduceMode, showsChrome, startMode,
} from './modes';
export {LOCKED_VIEWS, tileTitle} from './tileContract';
export {default as CustomiseDashboard} from './CustomiseDashboard';
export {
  moveTile, sameLayout, setHidden, setLockedView, setMuted, setQuietHours,
} from './layout';
export {desktopAttention, useAttentionBridge} from './attentionBridge';
