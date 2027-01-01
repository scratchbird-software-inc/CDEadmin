/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {composeOperationDefinition} from './operationIcons';
import AddCircleIcon from '../../../assets/cdeadmin/commands/add-circle.svg?svgr';
import ArrowAllDirectionIcon from '../../../assets/cdeadmin/commands/arrow-all-direction.svg?svgr';
import CalendarClockIcon from '../../../assets/cdeadmin/commands/calendar-clock.svg?svgr';
import CancelCircleIcon from '../../../assets/cdeadmin/commands/cancel-circle.svg?svgr';
import CodeIcon from '../../../assets/cdeadmin/commands/code.svg?svgr';
import CommandLineIcon from '../../../assets/cdeadmin/commands/command-line.svg?svgr';
import ConnectIcon from '../../../assets/cdeadmin/commands/connect.svg?svgr';
import CopyIcon from '../../../assets/cdeadmin/commands/copy01.svg?svgr';
import DatabaseAddIcon from '../../../assets/cdeadmin/commands/database-add.svg?svgr';
import DatabaseBackupIcon from '../../../assets/cdeadmin/commands/database-backup.svg?svgr';
import DatabaseRestoreIcon from '../../../assets/cdeadmin/commands/database-restore.svg?svgr';
import DeleteIcon from '../../../assets/cdeadmin/commands/delete02.svg?svgr';
import DownloadIcon from '../../../assets/cdeadmin/commands/download01.svg?svgr';
import EditIcon from '../../../assets/cdeadmin/commands/edit01.svg?svgr';
import EyeIcon from '../../../assets/cdeadmin/commands/eye.svg?svgr';
import FileAddIcon from '../../../assets/cdeadmin/commands/file-add.svg?svgr';
import FilterIcon from '../../../assets/cdeadmin/commands/filter.svg?svgr';
import GitCompareIcon from '../../../assets/cdeadmin/commands/git-compare.svg?svgr';
import HelpCircleIcon from '../../../assets/cdeadmin/commands/help-circle.svg?svgr';
import HistoryIcon from '../../../assets/cdeadmin/commands/history.svg?svgr';
import InformationCircleIcon from '../../../assets/cdeadmin/commands/information-circle.svg?svgr';
import LinkIcon from '../../../assets/cdeadmin/commands/link01.svg?svgr';
import LockIcon from '../../../assets/cdeadmin/commands/lock.svg?svgr';
import MenuCircleIcon from '../../../assets/cdeadmin/commands/menu-circle.svg?svgr';
import PlayCircleIcon from '../../../assets/cdeadmin/commands/play-circle.svg?svgr';
import PrinterIcon from '../../../assets/cdeadmin/commands/printer.svg?svgr';
import RefreshIcon from '../../../assets/cdeadmin/commands/refresh.svg?svgr';
import SaveIcon from '../../../assets/cdeadmin/commands/save.svg?svgr';
import SearchIcon from '../../../assets/cdeadmin/commands/search01.svg?svgr';
import SettingsIcon from '../../../assets/cdeadmin/commands/settings02.svg?svgr';
import ShieldUserIcon from '../../../assets/cdeadmin/commands/shield-user.svg?svgr';
import SortIcon from '../../../assets/cdeadmin/commands/sort-by-down01.svg?svgr';
import TransactionIcon from '../../../assets/cdeadmin/commands/transaction.svg?svgr';
import UnlinkIcon from '../../../assets/cdeadmin/commands/unlink01.svg?svgr';
import UploadIcon from '../../../assets/cdeadmin/commands/upload01.svg?svgr';
import SBStudioIcon from '../../../assets/cdeadmin/branding/scratchrobin.svg?svgr';
import SBStudioDarkIcon from '../../../assets/cdeadmin/branding/scratchrobin-dark.svg?svgr';
import ScratchBirdBrandIcon from '../../../assets/cdeadmin/branding/scratchbird.svg?svgr';
import ScratchBirdBrandDarkIcon from '../../../assets/cdeadmin/branding/scratchbird-dark.svg?svgr';
import ScratchWeaverBrandIcon from '../../../assets/cdeadmin/branding/scratchweaver.svg?svgr';
import ScratchWeaverBrandDarkIcon from '../../../assets/cdeadmin/branding/scratchweaver-dark.svg?svgr';
import DdnBrandIcon from '../../../assets/cdeadmin/branding/ddn.svg?svgr';
import DdnBrandDarkIcon from '../../../assets/cdeadmin/branding/ddn-dark.svg?svgr';
import OpenSourceBrandIcon from '../../../assets/cdeadmin/branding/opensource.svg?svgr';
import OpenSourceBrandDarkIcon from '../../../assets/cdeadmin/branding/opensource-dark.svg?svgr';
import DataEngineManagerModuleIcon from '../../../assets/cdeadmin/tools/module-data-engine-manager.svg?svgr';
import AnalyticsModuleIcon from '../../../assets/cdeadmin/tools/module-analytics.svg?svgr';
import ProjectManagerModuleIcon from '../../../assets/cdeadmin/tools/module-project-manager.svg?svgr';
import HealthReporterModuleIcon from '../../../assets/cdeadmin/tools/module-health-reporter.svg?svgr';
import ReportingModuleIcon from '../../../assets/cdeadmin/tools/module-reporting.svg?svgr';
import DataDeveloperModuleIcon from '../../../assets/cdeadmin/tools/module-data-developer.svg?svgr';
import DesignPlanningModuleIcon from '../../../assets/cdeadmin/tools/module-design-planning.svg?svgr';
import {TIB_THREE_TONE_COMPONENTS} from './tibThreeToneCatalog';

function UndoIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" aria-hidden="true" {...props}>
      <path d="M5 9.5H14.5C17.5376 9.5 20 11.9624 20 15C20 18.0376 17.5376 20.5 14.5 20.5H10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8.5 5.5L4.5 9.5L8.5 13.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function RedoIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" aria-hidden="true" {...props}>
      <path d="M19 9.5H9.5C6.46243 9.5 4 11.9624 4 15C4 18.0376 6.46243 20.5 9.5 20.5H14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M15.5 5.5L19.5 9.5L15.5 13.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function CutIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="6" cy="6" r="3" />
      <circle cx="6" cy="18" r="3" />
      <line x1="20" y1="4" x2="8.12" y2="15.88" />
      <line x1="14.47" y1="14.48" x2="20" y2="20" />
      <line x1="8.12" y1="8.12" x2="12" y2="12" />
    </svg>
  );
}

function PasteIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
      <rect x="8" y="2" width="8" height="4" rx="1" />
    </svg>
  );
}

function SelectPointerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M5 3l14 7.5-6.2 1.8L10 19 5 3z" />
      <path d="M12.8 12.3L18 17.5" />
    </svg>
  );
}

function SelectMarqueeIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" strokeDasharray="3 3" aria-hidden="true" {...props}>
      <rect x="4" y="4" width="16" height="16" rx="2" />
    </svg>
  );
}

function AlignIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="4" x2="4" y2="20" />
      <rect x="8" y="6" width="12" height="4" rx="1" />
      <rect x="8" y="14" width="8" height="4" rx="1" />
    </svg>
  );
}

function LayersIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polygon points="12 2 2 7 12 12 22 7 12 2" />
      <polyline points="2 12 12 17 22 12" />
      <polyline points="2 17 12 22 22 17" />
    </svg>
  );
}

function PaletteEntitiesIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <line x1="17.5" y1="14" x2="17.5" y2="21" />
      <line x1="14" y1="17.5" x2="21" y2="17.5" />
    </svg>
  );
}

function PaletteUdtIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 7V4h16v3" />
      <line x1="12" y1="4" x2="12" y2="20" />
      <line x1="9" y1="20" x2="15" y2="20" />
    </svg>
  );
}

function EndpointSourceIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <ellipse cx="10" cy="6" rx="6" ry="2.5" />
      <path d="M4 6v10c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5V6" />
      <path d="M15 12h6m-2.5-2.5L21 12l-2.5 2.5" />
    </svg>
  );
}

function EndpointTargetIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 12h6m-2.5-2.5L9 12l-2.5 2.5" />
      <ellipse cx="15" cy="6" rx="5.5" ry="2.5" />
      <path d="M9.5 6v10c0 1.4 2.5 2.5 5.5 2.5s5.5-1.1 5.5-2.5V6" />
    </svg>
  );
}

function SendReviewIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </svg>
  );
}

function StatisticsBarChartIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 20h18" />
      <rect x="5" y="11" width="3.5" height="9" rx="0.8" />
      <rect x="10.25" y="6" width="3.5" height="14" rx="0.8" />
      <rect x="15.5" y="8.5" width="3.5" height="11.5" rx="0.8" />
    </svg>
  );
}

function DependenciesGraphIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="6" cy="12" r="3" />
      <circle cx="18" cy="6" r="3" />
      <circle cx="18" cy="18" r="3" />
      <path d="M8.7 10.7L15.3 7.3" />
      <path d="M8.7 13.3L15.3 16.7" />
    </svg>
  );
}

function DependentsGraphIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="6" cy="6" r="3" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="18" cy="12" r="3" />
      <path d="M8.7 7.3L15.3 10.7" />
      <path d="M8.7 16.7L15.3 13.3" />
    </svg>
  );
}

function QueryPauseIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="6" y="4" width="4" height="16" rx="1" />
      <rect x="14" y="4" width="4" height="16" rx="1" />
    </svg>
  );
}

function FetchLimitsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="6" x2="20" y2="6" />
      <circle cx="9" cy="6" r="2" />
      <line x1="4" y1="12" x2="20" y2="12" />
      <circle cx="15" cy="12" r="2" />
      <line x1="4" y1="18" x2="20" y2="18" />
      <circle cx="11" cy="18" r="2" />
    </svg>
  );
}

function InspectorDrawerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <line x1="15" y1="4" x2="15" y2="20" />
    </svg>
  );
}

function ServerHostIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="18" height="7" rx="2" />
      <rect x="3" y="14" width="18" height="7" rx="2" />
      <circle cx="7" cy="6.5" r="1" fill="currentColor" />
      <circle cx="7" cy="17.5" r="1" fill="currentColor" />
      <line x1="11" y1="6.5" x2="17" y2="6.5" />
      <line x1="11" y1="17.5" x2="17" y2="17.5" />
    </svg>
  );
}

function EmbeddedHostIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <line x1="8" y1="20" x2="16" y2="20" />
      <line x1="12" y1="16" x2="12" y2="20" />
    </svg>
  );
}

// Original glyphs drawn for ScratchBird Studio (PostgreSQL Licence), used by the BI library.
function MoveToIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 9V6.5A1.5 1.5 0 0 1 5.5 5H10l1.6 2h6.9A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5V15" />
      <line x1="2" y1="12" x2="12" y2="12" />
      <polyline points="9 9 12 12 9 15" />
    </svg>
  );
}

function PinIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="8" r="4.5" />
      <circle cx="12" cy="8" r="1.4" fill="currentColor" stroke="none" />
      <line x1="12" y1="12.5" x2="12" y2="21" />
    </svg>
  );
}

function TagIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 4h8.2a2 2 0 0 1 1.4.6l6.2 6.2a2 2 0 0 1 0 2.8l-5.6 5.6a2 2 0 0 1-2.8 0L4.6 12.6A2 2 0 0 1 4 11.2V4z" />
      <circle cx="8.5" cy="8.5" r="1.3" fill="currentColor" stroke="none" />
    </svg>
  );
}

function SectionTagIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
      <circle cx="7" cy="7" r="1.3" fill="currentColor" />
    </svg>
  );
}

function SectionColumnsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <line x1="9" y1="3" x2="9" y2="21" />
      <line x1="15" y1="3" x2="15" y2="21" />
    </svg>
  );
}

function SectionConstraintsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <polyline points="9 12 11 14 15 10" />
    </svg>
  );
}

function SectionIndexesIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="8" y1="6" x2="21" y2="6" />
      <line x1="8" y1="12" x2="21" y2="12" />
      <line x1="8" y1="18" x2="21" y2="18" />
      <polyline points="3 6 4.5 7.5 6.5 5" />
      <polyline points="3 12 4.5 13.5 6.5 11" />
      <polyline points="3 18 4.5 19.5 6.5 17" />
    </svg>
  );
}

function SectionCommentsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function SectionOperationsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
    </svg>
  );
}

function NavigationSidebarIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <line x1="9" y1="4" x2="9" y2="20" />
      <line x1="5.5" y1="8.5" x2="7" y2="8.5" />
      <line x1="5.5" y1="12" x2="7" y2="12" />
    </svg>
  );
}

function ViewToolbarIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <line x1="3" y1="9.5" x2="21" y2="9.5" />
      <line x1="6.5" y1="6.8" x2="9.5" y2="6.8" />
      <line x1="12" y1="6.8" x2="15" y2="6.8" />
    </svg>
  );
}

function ViewStatusBarIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <line x1="3" y1="15.5" x2="21" y2="15.5" />
      <circle cx="6.5" cy="17.8" r="0.8" fill="currentColor" />
      <line x1="9.5" y1="17.8" x2="15.5" y2="17.8" />
    </svg>
  );
}

function ExternalWindowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M14 4h6v6" />
      <path d="M10 14L20 4" />
      <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
    </svg>
  );
}

function CustomizeSlidersIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="21" x2="4" y2="14" />
      <line x1="4" y1="10" x2="4" y2="3" />
      <line x1="12" y1="21" x2="12" y2="12" />
      <line x1="12" y1="8" x2="12" y2="3" />
      <line x1="20" y1="21" x2="20" y2="16" />
      <line x1="20" y1="12" x2="20" y2="3" />
      <line x1="2" y1="14" x2="6" y2="14" />
      <line x1="10" y1="8" x2="14" y2="8" />
      <line x1="18" y1="16" x2="22" y2="16" />
    </svg>
  );
}

function FolderObjectIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" />
    </svg>
  );
}

function DrawerCloseIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <line x1="9" y1="4" x2="9" y2="20" />
      <path d="M16 9.5L13.5 12L16 14.5" />
    </svg>
  );
}

function SignOutIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" y1="12" x2="9" y2="12" />
    </svg>
  );
}

function UnlockOpenIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="4" y="11" width="16" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 7.6-1.7" />
    </svg>
  );
}

function MoveUpIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="12" y1="19" x2="12" y2="5" />
      <polyline points="6 11 12 5 18 11" />
    </svg>
  );
}

function MoveDownIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="12" y1="5" x2="12" y2="19" />
      <polyline points="18 13 12 19 6 13" />
    </svg>
  );
}

function ColorPaletteIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3a9 9 0 1 0 0 18h1.5a2.5 2.5 0 0 0 0-5H12a2 2 0 0 1 0-4h4.5A4.5 4.5 0 0 0 21 7.5C21 5 16.97 3 12 3z" />
      <circle cx="7.5" cy="10.5" r="1" fill="currentColor" />
      <circle cx="10.5" cy="7" r="1" fill="currentColor" />
      <circle cx="7.5" cy="14.5" r="1" fill="currentColor" />
    </svg>
  );
}

function FontSizeIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="4 7 4 4 16 4 16 7" />
      <line x1="10" y1="4" x2="10" y2="20" />
      <line x1="7" y1="20" x2="13" y2="20" />
      <line x1="15" y1="12" x2="21" y2="12" />
      <line x1="18" y1="12" x2="18" y2="20" />
    </svg>
  );
}

function StatusInProgressIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

function StatusInReviewIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <circle cx="11.5" cy="14.5" r="2.5" />
      <line x1="13.5" y1="16.5" x2="16" y2="19" />
    </svg>
  );
}

function AcceptVersionIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="9" />
      <polyline points="8.5 12.5 11 15 16 9.5" />
    </svg>
  );
}

function BranchDraftIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="6" cy="18" r="2.5" />
      <circle cx="18" cy="8" r="2.5" />
      <line x1="6" y1="8.5" x2="6" y2="15.5" />
      <path d="M18 10.5c0 4.5-12 2-12 5" />
    </svg>
  );
}

function GitSyncIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="3" />
      <line x1="3" y1="12" x2="9" y2="12" />
      <line x1="15" y1="12" x2="21" y2="12" />
      <polyline points="17 8 21 12 17 16" />
      <polyline points="7 16 3 12 7 8" />
    </svg>
  );
}

function WhereUsedIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="11" cy="11" r="6" />
      <line x1="20" y1="20" x2="15.4" y2="15.4" />
      <circle cx="11" cy="11" r="2" />
    </svg>
  );
}

function RecomputeLayoutIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="7" height="6" rx="1.2" />
      <rect x="14" y="3" width="7" height="6" rx="1.2" />
      <rect x="8.5" y="15" width="7" height="6" rx="1.2" />
      <path d="M6.5 9v3h11V9" />
      <line x1="12" y1="12" x2="12" y2="15" />
    </svg>
  );
}

function SketchLookIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 19l7-7 3 3-7 7-3-3z" />
      <path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z" />
      <path d="M2 2l7.5 7.5" />
    </svg>
  );
}

function PromoteWhiteboardIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="13" width="8" height="7" rx="1.5" strokeDasharray="2.5 2.5" />
      <rect x="13" y="4" width="8" height="7" rx="1.5" />
      <path d="M7 11V7h4" />
      <polyline points="9 5 11 7 9 9" />
    </svg>
  );
}

function LevelConceptualIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M9 18h6" />
      <path d="M10 21h4" />
      <path d="M12 3a6 6 0 0 0-3.8 10.6c.7.6 1.3 1.4 1.5 2.4h4.6c.2-1 .8-1.8 1.5-2.4A6 6 0 0 0 12 3z" />
    </svg>
  );
}

function LevelLogicalIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="7" height="7" rx="1.5" />
      <rect x="14" y="13" width="7" height="7" rx="1.5" />
      <path d="M10 7.5h4v9" />
    </svg>
  );
}

function LevelPhysicalIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <ellipse cx="12" cy="5.5" rx="7" ry="2.5" />
      <path d="M5 5.5v6.5c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V5.5" />
      <path d="M5 12v6.5c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V12" />
    </svg>
  );
}

function LevelDeploymentIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6.5 17H18a4 4 0 0 0 .5-7.97A5.5 5.5 0 0 0 7.7 7.5 4.5 4.5 0 0 0 6.5 17z" />
      <line x1="12" y1="17" x2="12" y2="21" />
      <line x1="8" y1="21" x2="16" y2="21" />
    </svg>
  );
}

function PinNodeIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M9 4h6l-1 6 3 3v2H7v-2l3-3-1-6z" />
      <line x1="12" y1="15" x2="12" y2="21" />
    </svg>
  );
}

function NamingStandardsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
      <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
      <polyline points="9 10 11 12 15 8" />
    </svg>
  );
}

function EngineConvertIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="17 2 21 6 17 10" />
      <path d="M3 11V9a3 3 0 0 1 3-3h15" />
      <polyline points="7 22 3 18 7 14" />
      <path d="M21 13v2a3 3 0 0 1-3 3H3" />
    </svg>
  );
}

function SystemDriftIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="22 12 18 12 15 20 9 4 6 12 2 12" />
    </svg>
  );
}

function EnvMatrixIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="3" y1="15" x2="21" y2="15" />
      <line x1="9" y1="3" x2="9" y2="21" />
      <line x1="15" y1="3" x2="15" y2="21" />
    </svg>
  );
}

function DimensionObjectIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" />
      <polyline points="4 7.5 12 12 20 7.5" />
      <line x1="12" y1="12" x2="12" y2="21" />
    </svg>
  );
}

function HierarchyObjectIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="9" y="3" width="6" height="4" rx="1" />
      <rect x="3" y="15" width="6" height="4" rx="1" />
      <rect x="15" y="15" width="6" height="4" rx="1" />
      <path d="M12 7v4m-6 4v-4h12v4" />
    </svg>
  );
}

function MeasureObjectIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M18 4H6l6 8-6 8h12" />
    </svg>
  );
}

function StarSchemaIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="3" />
      <circle cx="12" cy="4" r="1.8" />
      <circle cx="19.5" cy="9.5" r="1.8" />
      <circle cx="17" cy="18.5" r="1.8" />
      <circle cx="7" cy="18.5" r="1.8" />
      <circle cx="4.5" cy="9.5" r="1.8" />
      <line x1="12" y1="9" x2="12" y2="5.8" />
      <line x1="14.8" y1="11" x2="17.8" y2="10" />
      <line x1="13.8" y1="14.4" x2="15.8" y2="17" />
      <line x1="10.2" y1="14.4" x2="8.2" y2="17" />
      <line x1="9.2" y1="11" x2="6.2" y2="10" />
    </svg>
  );
}

function UsageMatrixIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <line x1="9" y1="3" x2="9" y2="21" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <polyline points="12.5 15 14.5 17 18 13" />
    </svg>
  );
}

function AiDraftSparkleIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
      <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" />
    </svg>
  );
}

function LatticeReducerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polygon points="3 4 21 4 14 12.5 14 19 10 21 10 12.5 3 4" />
    </svg>
  );
}

function PerspectiveEyeIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function LocaleTranslationIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="3" y1="6" x2="13" y2="6" />
      <line x1="8" y1="3" x2="8" y2="6" />
      <path d="M5 6c0 4.5 3 8 7 9.5" />
      <path d="M11 6c-.5 3.5-3 7-7 9" />
      <path d="M13 20l4-9 4 9" />
      <line x1="14.5" y1="17" x2="19.5" y2="17" />
    </svg>
  );
}

function DashboardCardsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="8" height="9" rx="1.5" />
      <rect x="13" y="3" width="8" height="5" rx="1.5" />
      <rect x="13" y="10" width="8" height="11" rx="1.5" />
      <rect x="3" y="14" width="8" height="7" rx="1.5" />
    </svg>
  );
}

function AxisFormatIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="4 4 4 20 20 20" />
      <polyline points="8 15 12 10 15 13 19 7" />
    </svg>
  );
}

function AccessibleTableIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="3" y1="14.5" x2="21" y2="14.5" />
      <line x1="10" y1="9" x2="10" y2="20" />
    </svg>
  );
}

function CollectorSnapshotIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4.9 19.1A10 10 0 1 1 19.1 19.1" />
      <line x1="12" y1="12" x2="16" y2="8" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" />
    </svg>
  );
}

function SubscriptionsAlertsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  );
}

function EmbedSwitchIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="8 7 3 12 8 17" />
      <polyline points="16 7 21 12 16 17" />
      <line x1="14" y1="4" x2="10" y2="20" />
    </svg>
  );
}

function KioskDeviceIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="2" y="4" width="20" height="13" rx="2" />
      <line x1="8" y1="21" x2="16" y2="21" />
      <line x1="12" y1="17" x2="12" y2="21" />
      <circle cx="18" cy="8" r="1" fill="currentColor" />
    </svg>
  );
}

function UiScreenFrameIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="3" y1="8.5" x2="21" y2="8.5" />
      <circle cx="6" cy="6.3" r="0.7" fill="currentColor" />
      <circle cx="8.5" cy="6.3" r="0.7" fill="currentColor" />
    </svg>
  );
}

function UiGridControlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="5" width="18" height="14" rx="1.8" />
      <line x1="3" y1="9.5" x2="21" y2="9.5" />
      <line x1="9" y1="5" x2="9" y2="19" />
      <line x1="15" y1="5" x2="15" y2="19" />
    </svg>
  );
}

function UiDropdownControlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="7" width="18" height="10" rx="2" />
      <line x1="7" y1="12" x2="13" y2="12" />
      <polyline points="15.5 10.5 17.5 13 19.5 10.5" />
    </svg>
  );
}

function UiRadioControlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="7" cy="8" r="3" />
      <circle cx="7" cy="8" r="1.2" fill="currentColor" />
      <line x1="13" y1="8" x2="20" y2="8" />
      <circle cx="7" cy="16" r="3" />
      <line x1="13" y1="16" x2="20" y2="16" />
    </svg>
  );
}

function UiTabsControlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 9h18v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9z" />
      <path d="M3 9V6.5A1.5 1.5 0 0 1 4.5 5h4A1.5 1.5 0 0 1 10 6.5V9" />
      <path d="M10 9V6.5A1.5 1.5 0 0 1 11.5 5h4A1.5 1.5 0 0 1 17 6.5V9" />
    </svg>
  );
}

function UiRegionHotspotIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="4" y="5" width="16" height="14" rx="2" strokeDasharray="3 2.5" />
      <circle cx="12" cy="12" r="2.5" />
    </svg>
  );
}

function UiDataBindingIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <ellipse cx="7.5" cy="7" rx="4.5" ry="2" />
      <path d="M3 7v6c0 1.1 2 2 4.5 2S12 14.1 12 13V7" />
      <rect x="14" y="12" width="7" height="7" rx="1.5" />
      <path d="M12 10h4.5v2" />
    </svg>
  );
}

function UiScreenNavigationIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="2.5" y="5" width="7.5" height="6" rx="1.2" />
      <rect x="14" y="13" width="7.5" height="6" rx="1.2" />
      <path d="M10 8h5v5" />
      <polyline points="12.5 11 15 13.5 17.5 11" />
    </svg>
  );
}

function ScreenshotUploadIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="8.5" cy="9.5" r="1.5" />
      <polyline points="21 15 16 10 7 19" />
    </svg>
  );
}

function RedactRegionIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <line x1="6" y1="9" x2="18" y2="15" />
      <line x1="18" y1="9" x2="6" y2="15" />
    </svg>
  );
}

function TraceMeshIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="5" cy="5" r="2" />
      <circle cx="19" cy="5" r="2" />
      <circle cx="5" cy="19" r="2" />
      <circle cx="19" cy="19" r="2" />
      <line x1="7" y1="5" x2="17" y2="5" />
      <line x1="7" y1="19" x2="17" y2="19" />
      <line x1="5" y1="7" x2="5" y2="17" />
      <line x1="19" y1="7" x2="19" y2="17" />
      <line x1="6.5" y1="6.5" x2="17.5" y2="17.5" />
    </svg>
  );
}

function SqlBuilderIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <line x1="10" y1="6.5" x2="14" y2="6.5" />
      <path d="M5 15l3 3-3 3" />
      <line x1="10" y1="21" x2="19" y2="21" />
    </svg>
  );
}

function SavepointFlagIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M5 21V4h13l-2.5 4.5L18 13H5" />
    </svg>
  );
}

function ExportCsvIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="8" y1="13" x2="16" y2="13" />
      <line x1="8" y1="17" x2="16" y2="17" />
      <line x1="12" y1="11" x2="12" y2="19" />
    </svg>
  );
}

function ExportJsonIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 4H6a2 2 0 0 0-2 2v4a2 2 0 0 1-2 2 2 2 0 0 1 2 2v4a2 2 0 0 0 2 2h2" />
      <path d="M16 4h2a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2 2 2 0 0 0-2 2v4a2 2 0 0 1-2 2h-2" />
    </svg>
  );
}

function ConnectAsUserIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="9" cy="8" r="3.5" />
      <path d="M3 19c0-3 2.7-5 6-5s6 2 6 5" />
      <line x1="16" y1="11" x2="21" y2="11" />
      <polyline points="19 8.5 21.5 11 19 13.5" />
    </svg>
  );
}

function ManageRoutesIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="5" cy="6" r="2" />
      <circle cx="19" cy="6" r="2" />
      <circle cx="12" cy="19" r="2" />
      <path d="M7 6h10" />
      <path d="M6.5 7.5L11 17" />
      <path d="M17.5 7.5L13 17" />
    </svg>
  );
}

function BrowseDataGridIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="3" y1="14.5" x2="21" y2="14.5" />
      <line x1="9" y1="4" x2="9" y2="20" />
      <line x1="15" y1="4" x2="15" y2="20" />
    </svg>
  );
}

function EnginesToggleIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <ellipse cx="9" cy="6" rx="5.5" ry="2.2" />
      <path d="M3.5 6v8c0 1.2 2.5 2.2 5.5 2.2s5.5-1 5.5-2.2V6" />
      <rect x="13" y="13" width="8" height="5" rx="2.5" />
      <circle cx="18.5" cy="15.5" r="1.2" fill="currentColor" />
    </svg>
  );
}

function TruncateTableIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="9" y1="12.5" x2="15" y2="17.5" />
      <line x1="15" y1="12.5" x2="9" y2="17.5" />
    </svg>
  );
}

function CountRowsHashIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="9" x2="20" y2="9" />
      <line x1="4" y1="15" x2="20" y2="15" />
      <line x1="10" y1="3" x2="8" y2="21" />
      <line x1="16" y1="3" x2="14" y2="21" />
    </svg>
  );
}

function DockerContainerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="4" y="9" width="3.5" height="3.5" rx="0.5" />
      <rect x="8.5" y="9" width="3.5" height="3.5" rx="0.5" />
      <rect x="13" y="9" width="3.5" height="3.5" rx="0.5" />
      <rect x="8.5" y="4.5" width="3.5" height="3.5" rx="0.5" />
      <path d="M2 13.5h16.5c1.5 0 2.5-.8 3.5-2 0 4.5-3 7.5-9.5 7.5S2 16.5 2 13.5z" />
    </svg>
  );
}

function ProfilerStopwatchIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="13" r="8" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="13" x2="15" y2="15" />
      <line x1="9" y1="2" x2="15" y2="2" />
      <line x1="12" y1="2" x2="12" y2="5" />
    </svg>
  );
}

function BinlogReplayIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
      <polyline points="3 3 3 8 8 8" />
      <polygon points="10.5 9 16 12 10.5 15 10.5 9" />
    </svg>
  );
}

function LayoutGridModeIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="3" y1="9" x2="21" y2="9" />
      <line x1="3" y1="14.5" x2="21" y2="14.5" />
      <line x1="9" y1="4" x2="9" y2="20" />
      <line x1="15" y1="4" x2="15" y2="20" />
    </svg>
  );
}

function LayoutMiniFormsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3.5" width="18" height="7.5" rx="1.8" />
      <line x1="6" y1="6.5" x2="10" y2="6.5" />
      <line x1="13" y1="6.5" x2="18" y2="6.5" />
      <line x1="6" y1="8.8" x2="15" y2="8.8" />
      <rect x="3" y="13" width="18" height="7.5" rx="1.8" />
      <line x1="6" y1="16" x2="10" y2="16" />
      <line x1="13" y1="16" x2="18" y2="16" />
      <line x1="6" y1="18.3" x2="15" y2="18.3" />
    </svg>
  );
}

function LayoutHybridIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="3.5" width="18" height="4" rx="1" />
      <rect x="3" y="9" width="18" height="6.5" rx="1.5" />
      <line x1="6" y1="11.5" x2="11" y2="11.5" />
      <line x1="14" y1="11.5" x2="18" y2="11.5" />
      <line x1="6" y1="13.5" x2="16" y2="13.5" />
      <rect x="3" y="17" width="18" height="3.5" rx="1" />
    </svg>
  );
}

function LayoutSingleFormIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <rect x="6" y="7" width="5" height="3" rx="0.6" />
      <rect x="13" y="7" width="5" height="3" rx="0.6" />
      <rect x="6" y="12.5" width="12" height="4.5" rx="0.6" />
    </svg>
  );
}

function LayoutHybridEditIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="14" height="15" rx="1.8" />
      <line x1="3" y1="9" x2="17" y2="9" />
      <line x1="9.5" y1="4" x2="9.5" y2="19" />
      <path d="M15.5 16.5l4.2-4.2a1.4 1.4 0 0 1 2 2l-4.2 4.2-2.6.6.6-2.6z" />
    </svg>
  );
}

function NavFirstIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="6" y1="6" x2="6" y2="18" />
      <polyline points="17 6 10 12 17 18" />
    </svg>
  );
}

function NavPrevPageIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="13 6 7 12 13 18" />
      <polyline points="19 6 13 12 19 18" />
    </svg>
  );
}

function NavPrevRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="15 6 9 12 15 18" />
    </svg>
  );
}

function DebugContinueIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M5.5 5v14" />
      <path d="M10 5.5 19 12l-9 6.5z" />
    </svg>
  );
}

function DebugStopIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="9.5" />
      <rect x="8.5" y="8.5" width="7" height="7" rx="1" fill="currentColor" />
    </svg>
  );
}

function DebugStepIntoIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3.5v9" />
      <path d="m8.5 9.5 3.5 3.5 3.5-3.5" />
      <circle cx="12" cy="18.5" r="2" fill="currentColor" />
    </svg>
  );
}

function DebugStepOverIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4.5 14A7.5 7.5 0 0 1 19.5 14" />
      <path d="m16.5 11.2 3 2.8 2.8-3" />
      <circle cx="12" cy="18.5" r="2" fill="currentColor" />
    </svg>
  );
}

function DebugToggleBreakpointIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="9" cy="12" r="5" fill="currentColor" />
      <path d="M17 12h4" />
    </svg>
  );
}

function DebugClearBreakpointsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="9" cy="7.5" r="2.7" fill="currentColor" />
      <circle cx="9" cy="16.5" r="2.7" fill="currentColor" />
      <path d="m14.5 5 6 14" />
    </svg>
  );
}

function DebugParametersPanelIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4.5 7.5h6M14 7.5h5.5M4.5 16.5h3.5M11.5 16.5h8" />
      <circle cx="12" cy="7.5" r="1.6" />
      <circle cx="9.7" cy="16.5" r="1.6" />
    </svg>
  );
}

function DebugVariablesPanelIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8.5 4H5v16h3.5M15.5 4H19v16h-3.5" />
      <path d="m9.8 9.5 4.4 5M14.2 9.5l-4.4 5" />
    </svg>
  );
}

function DebugMessagesPanelIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M5 5.5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-8l-4.5 3.5v-3.5H5a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1z" />
      <path d="M8 10h8M8 13h5" />
    </svg>
  );
}

function DebugResultPanelIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="4" y="5" width="16" height="14" rx="2" />
      <path d="M4 10h16M10 10v9" />
    </svg>
  );
}

function DebugStackPanelIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="9" y="4.5" width="11" height="4" rx="1" />
      <rect x="9" y="10" width="11" height="4" rx="1" />
      <rect x="9" y="15.5" width="11" height="4" rx="1" />
      <path d="M4.5 5v12.5M3 16l1.5 1.5L6 16" />
    </svg>
  );
}

function ColumnSettingsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 4h6v16H4zM14 4h6v6h-6z"/><path d="M14 15h6M14 19h6"/><circle cx="17" cy="15" r="1.4"/>
    </svg>
  );
}

function DisplayFormatIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 9l2.5-2.5V18"/><path d="M11.5 18h.01"/><rect x="15" y="6.5" width="5" height="11.5" rx="2.5"/>
    </svg>
  );
}

function BlobEditorIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6 3h8l4 4v14H6z"/><path d="M9 12h1M9 16h1M13 12h1M13 16h1"/>
    </svg>
  );
}

function SpatialInspectorIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 21s6-5.2 6-10a6 6 0 1 0-12 0c0 4.8 6 10 6 10z"/><circle cx="12" cy="11" r="2"/><path d="M3 21h4M17 21h4"/>
    </svg>
  );
}

function FontAlignmentIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 14l3-8 3 8M5 11.5h4"/><path d="M13 6h7M13 10h5M4 18h16"/>
    </svg>
  );
}

function RenameTabIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 8h7l2 2h9v9H3z"/><path d="M8 17l1-3 6-6 2 2-6 6z" />
    </svg>
  );
}

function ValueInspectorIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 5h12v9H3zM3 9.5h12M8 5v9"/><circle cx="17" cy="16" r="3.2"/><path d="M19.4 18.4L22 21"/>
    </svg>
  );
}

function InterfaceDesignerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3zM3 9h18M9 9v11"/><path d="M13 14l5 0M13 17h3"/>
    </svg>
  );
}

function AppearanceIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v17" /><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/>
    </svg>
  );
}

function CustomizeBarIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 6h18v5H3z"/><path d="M5.5 8.5h.01M9 8.5h.01M12.5 8.5h.01"/><path d="M4 16h16M4 20h16"/><circle cx="14" cy="16" r="1.6" fill="currentColor"/><circle cx="8" cy="20" r="1.6" fill="currentColor"/>
    </svg>
  );
}

function DrawerRightIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3zM15 4v16"/><path d="M11 12H7M9 10l-2 2 2 2"/>
    </svg>
  );
}

function SetParentIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="8" y="3" width="8" height="5" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/><rect x="14" y="16" width="7" height="5" rx="1"/><path d="M12 8v4M6.5 16v-4h11v4"/>
    </svg>
  );
}

function AttachTabIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 8h6l2 2h10v9H3z"/><path d="M12 16h5M15 14l2 2-2 2"/>
    </svg>
  );
}

function ClearFiltersIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18l-7 8.5V19l-4 2v-8.5z"/><path d="M16.5 15.5l4 4M20.5 15.5l-4 4"/>
    </svg>
  );
}

function HideColumnIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 3h8v18H8z"/><path d="M3 3l18 18"/>
    </svg>
  );
}

function RemoveRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 6h18v6H3z"/><path d="M8 18h8"/>
    </svg>
  );
}

function SaveLayoutIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h12l4 4v12H3z"/><path d="M7 4v5h7M7 20v-6h8v6"/>
    </svg>
  );
}

function MetricsPlanIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/><path d="M13 7l3-3 3 3"/>
    </svg>
  );
}

function GenerateSqlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 7l-2 5 2 5M10 7l2 5-2 5"/><path d="M17 4v4M15 6h4M19 14v4M17 16h4"/>
    </svg>
  );
}

function CopyTsvIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 8h13v13H8zM8 13h13M8 17h13M14 8v13"/><path d="M4 16V3h13"/>
    </svg>
  );
}

function StagedSqlIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3zM14 4v16"/><path d="M6 9l-1.5 2L6 13M10 9l1.5 2L10 13"/><path d="M16 8h3M16 12h3M16 16h3"/>
    </svg>
  );
}

function RelOneManyIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 12h7M10 12l8-6M10 12h8M10 12l8 6"/><path d="M3 8v8"/>
    </svg>
  );
}

function RelRolePlayingIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="9" width="6" height="6" rx="1"/><rect x="15" y="3" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M9 11l6-5M9 13l6 5"/>
    </svg>
  );
}

function AggregatePlanIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 20h16M6 20v-5h3v5M11 20V9h3v11M16 20V4h3v16"/>
    </svg>
  );
}

function KpiTileIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3z"/><path d="M7 15a5 5 0 0 1 10 0"/><path d="M12 15l3-4"/>
    </svg>
  );
}

function CrossFilterIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h12l-5 6v6l-2 1v-7z"/><path d="M15 15h6M18 12l3 3-3 3"/>
    </svg>
  );
}

function DrillThroughIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3v10M8 9l4 4 4-4"/><path d="M5 17h14M8 21h8"/>
    </svg>
  );
}

function DropdownSelectIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 5h18v6H3z"/><path d="M15 7.5l2 2 2-2"/><path d="M6 15h12M6 19h8"/>
    </svg>
  );
}

function RadioChoiceIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="6" cy="7" r="2.5"/><circle cx="6" cy="7" r="1" fill="currentColor"/><circle cx="6" cy="17" r="2.5"/><path d="M12 7h9M12 17h9"/>
    </svg>
  );
}

function ImageRegionIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3z"/><path d="M8 9h8v6H8z" strokeDasharray="2 2"/><path d="M3 17l5-4M21 16l-4-3"/>
    </svg>
  );
}

function ScreenNavigationIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="7" height="6" rx="1"/><rect x="14" y="14" width="7" height="6" rx="1"/><path d="M6.5 10v5h7.5M11.5 12.5L14 15l-2.5 2.5"/>
    </svg>
  );
}

function TabsSectionIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 20V9h18v11z"/><path d="M3 9V5h6v4M9 9V5h6v4"/>
    </svg>
  );
}

function DuplicateRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h14v5H3zM7 13h14v5H7z"/><path d="M5 11.5v3"/>
    </svg>
  );
}

function CopyColumnNameIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 5h8v14H4z"/><path d="M15 9h6M15 13h6M15 17h4"/>
    </svg>
  );
}

function CopyColumnIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M9 3h9v14H9z"/><path d="M5 7v14h9"/><path d="M12 8h3M12 12h3"/>
    </svg>
  );
}

function InsertRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 5h18v5H3z"/><path d="M12 14v6M9 17h6"/>
    </svg>
  );
}

function RevertRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v6H3z"/><path d="M9 14H6l2-2M6 14l2 2"/><path d="M6 14h8a4 4 0 0 1 0 8h-3"/>
    </svg>
  );
}

function FilterOptionsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18l-7 8.5V19l-4 2v-8.5z"/><circle cx="18" cy="18" r="2.2" fill="currentColor"/>
    </svg>
  );
}

function SelectColumnIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 3h8v18H8z"/><path d="M11 9l2 2 3-4"/>
    </svg>
  );
}

function ToggleColumnSelectionIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 3h8v18H3z"/><path d="M15 6h6M15 12h6M15 18h6"/><path d="M5.5 11l1.5 1.5L9 9"/>
    </svg>
  );
}

function ColumnOrderIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 4h5v16H4zM15 4h5v16h-5z"/><path d="M10.5 9h3M12.5 7l1.5 2-1.5 2M13.5 15h-3M11.5 13l-1.5 2 1.5 2"/>
    </svg>
  );
}

function FormFieldOrderIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3z"/><path d="M7 8h6M7 12h10M7 16h6"/><path d="M17 7v3M15.5 8.5L17 7l1.5 1.5"/>
    </svg>
  );
}

function ExportPdfIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6 3h8l4 4v14H6zM14 3v4h4"/><path d="M8.5 17v-5h1.2a1.4 1.4 0 0 1 0 2.8H8.5M12.5 12v5h.8a2.5 2.5 0 0 0 0-5z"/>
    </svg>
  );
}

function InProcessIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/>
    </svg>
  );
}

function ClearConsoleIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3z"/><path d="M7 9l3 3-3 3M12 16h5"/><path d="M15 8l4 4M19 8l-4 4"/>
    </svg>
  );
}

function JumpRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 6h16M4 12h10M4 18h16"/><path d="M17 9l3 3-3 3"/>
    </svg>
  );
}

function SnippetsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M8 4H5v16h3M16 4h3v16h-3"/><path d="M9 9h6M9 13h6M9 17h3"/>
    </svg>
  );
}

function NotificationsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6 17v-6a6 6 0 0 1 12 0v6l2 2H4z"/><path d="M10 21h4"/>
    </svg>
  );
}

function OpenSqlFileIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 6h6l2 2h10v11H3z"/><path d="M12 17v-5M9.5 14.5L12 12l2.5 2.5"/>
    </svg>
  );
}

function ToggleEditIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 5h18v14H3z"/><path d="M3 10h18M9 5v14"/><path d="M13 17l5-5 1.5 1.5-5 5H13z"/>
    </svg>
  );
}

function AutoRefreshIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/><path d="M12 8v4l2.5 1.5"/>
    </svg>
  );
}

function ExportDdnIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 15h6M12.5 12.5L15 15l-2.5 2.5"/>
    </svg>
  );
}

function ImportDdnIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M15 15H9M11.5 12.5L9 15l2.5 2.5"/>
    </svg>
  );
}

function RegisterDatabaseIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M4 5c0-1.1 3.6-2 8-2s8 .9 8 2-3.6 2-8 2-8-.9-8-2zM4 5v10c0 1.1 3.6 2 8 2"/><path d="M4 10c0 1.1 3.6 2 8 2"/><path d="M17 15v6M14 18h6"/>
    </svg>
  );
}

function RemoveServerIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3" y="4" width="18" height="6" rx="1"/><rect x="3" y="12" width="12" height="6" rx="1"/><path d="M17 17l4 4M21 17l-4 4"/>
    </svg>
  );
}

function ConfigureEnginesIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/><path d="M8 11h8M8 14h8" /><circle cx="14" cy="11" r="1.3" fill="currentColor"/><circle cx="10" cy="14" r="1.3" fill="currentColor"/>
    </svg>
  );
}

function StatusBarIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3z"/><path d="M3 16h18"/><path d="M6 18.2h3M12 18.2h2"/>
    </svg>
  );
}

function ApplicationSettingsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 4h18v16H3zM3 9h18"/><circle cx="13" cy="15" r="2.4"/><path d="M13 11.2v1.4M13 17.4v1.4M9.2 15h1.4M15.4 15h1.4"/>
    </svg>
  );
}

function GlobalSettingsIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c3 3.2 3 13.8 0 17M12 3.5c-3 3.2-3 13.8 0 17"/>
    </svg>
  );
}

function InlineTextEditIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M3 6h18v12H3z"/><path d="M7 10h6M7 14h10"/><path d="M17 9v3"/>
    </svg>
  );
}

function ResetLayoutIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect x="3.5" y="4.5" width="17" height="15" rx="2" />
      <path d="M10 4.5v15M10 12h10.5" />
      <path d="M5.2 8.2h2.6" />
    </svg>
  );
}

function NavNextRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="9 6 15 12 9 18" />
    </svg>
  );
}

function NavNextPageIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="5 6 11 12 5 18" />
      <polyline points="11 6 17 12 11 18" />
    </svg>
  );
}

function NavLastIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <polyline points="7 6 14 12 7 18" />
      <line x1="18" y1="6" x2="18" y2="18" />
    </svg>
  );
}

function BookmarkToggleIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M7 4h10a1 1 0 0 1 1 1v15l-6-3.6L6 20V5a1 1 0 0 1 1-1z" />
      <line x1="12" y1="8" x2="12" y2="12" />
      <circle cx="12" cy="14.6" r="0.6" fill="currentColor" />
    </svg>
  );
}

function BookmarkPrevIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="7" y1="6" x2="7" y2="13.5" />
      <circle cx="7" cy="17.2" r="0.9" fill="currentColor" />
      <polyline points="18 7 12 12 18 17" />
    </svg>
  );
}

function BookmarkNextIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="6" y1="6" x2="6" y2="13.5" />
      <circle cx="6" cy="17.2" r="0.9" fill="currentColor" />
      <polyline points="11 7 17 12 11 17" />
    </svg>
  );
}

function LocateRowIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="2" />
      <line x1="12" y1="3" x2="12" y2="6" />
      <line x1="12" y1="18" x2="12" y2="21" />
      <line x1="3" y1="12" x2="6" y2="12" />
      <line x1="18" y1="12" x2="21" y2="12" />
    </svg>
  );
}

function AlignLeftIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true" {...props}>
      <line x1="4" y1="6" x2="20" y2="6" />
      <line x1="4" y1="10" x2="15" y2="10" />
      <line x1="4" y1="14" x2="20" y2="14" />
      <line x1="4" y1="18" x2="13" y2="18" />
    </svg>
  );
}

function AlignCenterIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true" {...props}>
      <line x1="4" y1="6" x2="20" y2="6" />
      <line x1="7" y1="10" x2="17" y2="10" />
      <line x1="4" y1="14" x2="20" y2="14" />
      <line x1="8" y1="18" x2="16" y2="18" />
    </svg>
  );
}

function AlignRightIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true" {...props}>
      <line x1="4" y1="6" x2="20" y2="6" />
      <line x1="9" y1="10" x2="20" y2="10" />
      <line x1="4" y1="14" x2="20" y2="14" />
      <line x1="11" y1="18" x2="20" y2="18" />
    </svg>
  );
}

function AlignJustifyIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true" {...props}>
      <line x1="4" y1="6" x2="20" y2="6" />
      <line x1="4" y1="10" x2="20" y2="10" />
      <line x1="4" y1="14" x2="20" y2="14" />
      <line x1="4" y1="18" x2="20" y2="18" />
    </svg>
  );
}

function VAlignTopIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="4" x2="20" y2="4" />
      <line x1="12" y1="8" x2="12" y2="20" />
      <polyline points="8 12 12 8 16 12" />
    </svg>
  );
}

function VAlignMiddleIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="12" x2="20" y2="12" />
      <polyline points="9 6 12 9 15 6" />
      <polyline points="9 18 12 15 15 18" />
    </svg>
  );
}

function VAlignBottomIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="20" x2="20" y2="20" />
      <line x1="12" y1="4" x2="12" y2="16" />
      <polyline points="8 12 12 16 16 12" />
    </svg>
  );
}

function WrapNoneIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="3" y1="12" x2="21" y2="12" />
      <polyline points="17 8 21 12 17 16" />
    </svg>
  );
}

function WrapFullIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <line x1="4" y1="7" x2="20" y2="7" />
      <path d="M4 12h13a3 3 0 0 1 0 6h-5" />
      <polyline points="14 16 12 18 14 20" />
    </svg>
  );
}

function SetNullIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true" {...props}>
      <circle cx="12" cy="12" r="7.5" />
      <line x1="6" y1="18" x2="18" y2="6" />
    </svg>
  );
}

export const ICON_CATEGORIES = Object.freeze({
  ACTION: 'action',
  BRAND: 'brand',
  ENGINE: 'engine',
  OBJECT: 'object',
  STATUS: 'status',
  TOOL: 'tool',
});

export const ENGINE_IDS = Object.freeze([
  'apache_ignite', 'cassandra', 'clickhouse', 'cockroachdb', 'dolt',
  'duckdb', 'firebird', 'foundationdb', 'immudb', 'influxdb', 'mariadb',
  'milvus', 'mongodb', 'mysql', 'neo4j', 'opensearch', 'postgresql',
  'redis', 'scratchbird', 'sqlite', 'tidb', 'tikv', 'vitess', 'xtdb',
  'yugabytedb',
]);

const OBJECT_CLASSES = Object.freeze({
  unknown: 'icon-object',
  server: 'icon-server',
  instance: 'icon-server',
  cluster: 'icon-server-group',
  database: 'icon-database',
  catalog: 'icon-database',
  schema: 'icon-schema',
  keyspace: 'icon-schema',
  table: 'icon-table',
  columnar_table: 'icon-table',
  wide_column_table: 'icon-table',
  view: 'icon-view',
  materialized_view: 'icon-mview',
  mview: 'icon-mview',
  column: 'icon-column',
  domain: 'icon-domain',
  type: 'icon-type',
  sequence: 'icon-sequence',
  function: 'icon-function',
  procedure: 'icon-procedure',
  package: 'icon-package',
  trigger: 'icon-trigger',
  index: 'icon-index',
  constraint: 'icon-check_constraint',
  role: 'icon-role',
  user: 'icon-role',
  grant: 'icon-security',
  privilege: 'icon-security',
  extension: 'icon-extension',
  plugin: 'icon-extension',
  partition: 'icon-partition',
  tablespace: 'icon-tablespace',
  filespace: 'icon-tablespace',
  replication: 'icon-publication',
  job: 'icon-pga_job',
  event: 'icon-event_trigger',
  collection: 'icon-coll-table',
  document: 'icon-file',
  validation_rule: 'icon-check_constraint',
  aggregation_pipeline: 'icon-query-tool',
  replica_set: 'icon-server-group',
  sharding: 'icon-partition',
  node: 'icon-server',
  relationship: 'icon-dependency',
  label: 'icon-collation',
  graph_projection: 'icon-erd',
  transaction: 'icon-commit',
  query_plan: 'icon-query-tool',
  cluster_member: 'icon-server',
  key: 'icon-key',
  ttl: 'icon-clock',
  stream: 'icon-query-tool',
  pubsub: 'icon-publication',
  consumer_group: 'icon-role',
  module: 'icon-extension',
  acl: 'icon-security',
  index_alias: 'icon-synonym',
  template: 'icon-template',
  pipeline: 'icon-query-tool',
  shard: 'icon-partition',
  snapshot: 'icon-backup',
  ingest_processor: 'icon-query-tool',
  measurement: 'icon-statistics',
  tag: 'icon-collation',
  field: 'icon-column',
  retention_policy: 'icon-clock',
  vector_collection: 'icon-coll-table',
  vector: 'icon-type',
  semantic_model: 'icon-erd',
});

const ACTION_COMPONENTS = Object.freeze({
  about: InformationCircleIcon,
  accept_version: AcceptVersionIcon,
  accessible_table: AccessibleTableIcon,
  add: AddCircleIcon,
  ai_draft: AiDraftSparkleIcon,
  align: AlignIcon,
  align_center: AlignCenterIcon,
  align_justify: AlignJustifyIcon,
  align_left: AlignLeftIcon,
  align_right: AlignRightIcon,
  alter: EditIcon,
  attach: LinkIcon,
  axis_format: AxisFormatIcon,
  backup: DatabaseBackupIcon,
  bookmark_next: BookmarkNextIcon,
  bookmark_prev: BookmarkPrevIcon,
  bookmark_toggle: BookmarkToggleIcon,
  branch_draft: BranchDraftIcon,
  browse_data: BrowseDataGridIcon,
  cancel: CancelCircleIcon,
  check: AcceptVersionIcon,
  checkpoints: HistoryIcon,
  close: CancelCircleIcon,
  collector_snapshot: CollectorSnapshotIcon,
  command_palette: CommandLineIcon,
  comment: SectionCommentsIcon,
  commit: SaveIcon,
  compare: GitCompareIcon,
  compare_run: RefreshIcon,
  connect: ConnectIcon,
  connect_as: ConnectAsUserIcon,
  copy: CopyIcon,
  count_rows: CountRowsHashIcon,
  create: AddCircleIcon,
  create_database: DatabaseAddIcon,
  customize: CustomizeSlidersIcon,
  cut: CutIcon,
  dashboard_cards: DashboardCardsIcon,
  delete: DeleteIcon,
  dependencies: DependenciesGraphIcon,
  dependents: DependentsGraphIcon,
  detach: UnlinkIcon,
  disconnect: UnlinkIcon,
  documentation: HelpCircleIcon,
  drawer_close: DrawerCloseIcon,
  drop: DeleteIcon,
  duplicate: CopyIcon,
  edit: EditIcon,
  embed_switch: EmbedSwitchIcon,
  embedded_host: EmbeddedHostIcon,
  endpoint_source: EndpointSourceIcon,
  endpoint_target: EndpointTargetIcon,
  engine_convert: EngineConvertIcon,
  engines: EnginesToggleIcon,
  env_matrix: EnvMatrixIcon,
  execute: PlayCircleIcon,
  explain: StatisticsBarChartIcon,
  export: DownloadIcon,
  export_csv: ExportCsvIcon,
  export_json: ExportJsonIcon,
  external: ExternalWindowIcon,
  external_link: ExternalWindowIcon,
  fetch_limits: FetchLimitsIcon,
  filter: FilterIcon,
  float: ArrowAllDirectionIcon,
  font_size: FontSizeIcon,
  git_sync: GitSyncIcon,
  help: HelpCircleIcon,
  history: HistoryIcon,
  import: UploadIcon,
  insert: AddCircleIcon,
  inspector_drawer: InspectorDrawerIcon,
  kiosk_device: KioskDeviceIcon,
  lattice_reducer: LatticeReducerIcon,
  layers: LayersIcon,
  layout_grid: LayoutGridModeIcon,
  layout_hybrid: LayoutHybridIcon,
  layout_hybrid_edit: LayoutHybridEditIcon,
  layout_mini_forms: LayoutMiniFormsIcon,
  layout_single_form: LayoutSingleFormIcon,
  level_conceptual: LevelConceptualIcon,
  level_deployment: LevelDeploymentIcon,
  level_logical: LevelLogicalIcon,
  level_physical: LevelPhysicalIcon,
  locale_translation: LocaleTranslationIcon,
  locate_row: LocateRowIcon,
  lock: LockIcon,
  maintenance: CustomizeSlidersIcon,
  manage_routes: ManageRoutesIcon,
  menu: MenuCircleIcon,
  monitor: StatisticsBarChartIcon,
  move: ArrowAllDirectionIcon,
  move_to: MoveToIcon,
  move_down: MoveDownIcon,
  move_up: MoveUpIcon,
  naming_standards: NamingStandardsIcon,
  debug_clear_breakpoints: DebugClearBreakpointsIcon,
  debug_continue: DebugContinueIcon,
  debug_messages_panel: DebugMessagesPanelIcon,
  debug_parameters_panel: DebugParametersPanelIcon,
  debug_result_panel: DebugResultPanelIcon,
  debug_stack_panel: DebugStackPanelIcon,
  debug_step_into: DebugStepIntoIcon,
  debug_step_over: DebugStepOverIcon,
  debug_stop: DebugStopIcon,
  debug_toggle_breakpoint: DebugToggleBreakpointIcon,
  debug_variables_panel: DebugVariablesPanelIcon,
  nav_first: NavFirstIcon,
  nav_last: NavLastIcon,
  nav_next_page: NavNextPageIcon,
  nav_next_row: NavNextRowIcon,
  nav_prev_page: NavPrevPageIcon,
  nav_prev_row: NavPrevRowIcon,
  new: FileAddIcon,
  open: EyeIcon,
  operation: SectionOperationsIcon,
  reset_layout: ResetLayoutIcon,
  register_database: RegisterDatabaseIcon,
  remove_server: RemoveServerIcon,
  configure_engines: ConfigureEnginesIcon,
  status_bar: StatusBarIcon,
  application_settings: ApplicationSettingsIcon,
  global_settings: GlobalSettingsIcon,
  inline_text_edit: InlineTextEditIcon,
  rel_one_many: RelOneManyIcon,
  rel_role_playing: RelRolePlayingIcon,
  aggregate_plan: AggregatePlanIcon,
  kpi_tile: KpiTileIcon,
  cross_filter: CrossFilterIcon,
  drill_through: DrillThroughIcon,
  dropdown_select: DropdownSelectIcon,
  radio_choice: RadioChoiceIcon,
  image_region: ImageRegionIcon,
  screen_navigation: ScreenNavigationIcon,
  tabs_section: TabsSectionIcon,
  duplicate_row: DuplicateRowIcon,
  copy_column_name: CopyColumnNameIcon,
  copy_column: CopyColumnIcon,
  insert_row: InsertRowIcon,
  revert_row: RevertRowIcon,
  filter_options: FilterOptionsIcon,
  select_column: SelectColumnIcon,
  toggle_column_selection: ToggleColumnSelectionIcon,
  column_order: ColumnOrderIcon,
  form_field_order: FormFieldOrderIcon,
  export_pdf: ExportPdfIcon,
  in_process: InProcessIcon,
  clear_console: ClearConsoleIcon,
  jump_row: JumpRowIcon,
  snippets: SnippetsIcon,
  notifications: NotificationsIcon,
  open_sql_file: OpenSqlFileIcon,
  toggle_edit: ToggleEditIcon,
  auto_refresh: AutoRefreshIcon,
  export_ddn: ExportDdnIcon,
  import_ddn: ImportDdnIcon,
  column_settings: ColumnSettingsIcon,
  display_format: DisplayFormatIcon,
  blob_editor: BlobEditorIcon,
  spatial_inspector: SpatialInspectorIcon,
  font_alignment: FontAlignmentIcon,
  rename_tab: RenameTabIcon,
  value_inspector: ValueInspectorIcon,
  interface_designer: InterfaceDesignerIcon,
  appearance: AppearanceIcon,
  customize_bar: CustomizeBarIcon,
  drawer_right: DrawerRightIcon,
  set_parent: SetParentIcon,
  attach_tab: AttachTabIcon,
  clear_filters: ClearFiltersIcon,
  hide_column: HideColumnIcon,
  remove_row: RemoveRowIcon,
  save_layout: SaveLayoutIcon,
  metrics_plan: MetricsPlanIcon,
  generate_sql: GenerateSqlIcon,
  copy_tsv: CopyTsvIcon,
  staged_sql: StagedSqlIcon,
  palette_color: ColorPaletteIcon,
  palette_entities: PaletteEntitiesIcon,
  palette_udt: PaletteUdtIcon,
  paste: PasteIcon,
  pause: QueryPauseIcon,
  perspective: PerspectiveEyeIcon,
  pin: PinIcon,
  pin_node: PinNodeIcon,
  play: PlayCircleIcon,
  preferences: CustomizeSlidersIcon,
  prepare_statement: EyeIcon,
  prepare_transaction: LockIcon,
  print: PrinterIcon,
  promote_whiteboard: PromoteWhiteboardIcon,
  properties: InformationCircleIcon,
  query_pause: QueryPauseIcon,
  recompute_layout: RecomputeLayoutIcon,
  redact_region: RedactRegionIcon,
  redo: RedoIcon,
  refresh: RefreshIcon,
  rename: EditIcon,
  restore: DatabaseRestoreIcon,
  rollback: HistoryIcon,
  save: SaveIcon,
  savepoint: SavepointFlagIcon,
  schedule: CalendarClockIcon,
  screenshot_upload: ScreenshotUploadIcon,
  script: CodeIcon,
  search: SearchIcon,
  section_columns: SectionColumnsIcon,
  section_comments: SectionCommentsIcon,
  section_constraints: SectionConstraintsIcon,
  section_indexes: SectionIndexesIcon,
  section_operations: SectionOperationsIcon,
  section_tags: SectionTagIcon,
  tag: TagIcon,
  security: ShieldUserIcon,
  select_marquee: SelectMarqueeIcon,
  select_pointer: SelectPointerIcon,
  send_review: SendReviewIcon,
  server_host: ServerHostIcon,
  set_null: SetNullIcon,
  settings: SettingsIcon,
  sign_out: SignOutIcon,
  sketch_look: SketchLookIcon,
  sort: SortIcon,
  source_endpoint: EndpointSourceIcon,
  sql_builder: SqlBuilderIcon,
  sql_preview: CodeIcon,
  star_schema: StarSchemaIcon,
  statistics: StatisticsBarChartIcon,
  status_in_progress: StatusInProgressIcon,
  status_in_review: StatusInReviewIcon,
  stop: CancelCircleIcon,
  subscriptions_alerts: SubscriptionsAlertsIcon,
  system_drift: SystemDriftIcon,
  target_endpoint: EndpointTargetIcon,
  terminal: CommandLineIcon,
  trace_mesh: TraceMeshIcon,
  transaction: TransactionIcon,
  truncate: TruncateTableIcon,
  tune: FetchLimitsIcon,
  undo: UndoIcon,
  unlock: UnlockOpenIcon,
  usage_matrix: UsageMatrixIcon,
  valign_bottom: VAlignBottomIcon,
  valign_middle: VAlignMiddleIcon,
  valign_top: VAlignTopIcon,
  view: EyeIcon,
  where_used: WhereUsedIcon,
  wrap_clamp: LayersIcon,
  wrap_full: WrapFullIcon,
  wrap_none: WrapNoneIcon,
});

const ACTION_INFERENCE = Object.freeze([
  ['create_database', /\b(?:create|new|register|add)[ _-]+database\b/],
  ['disconnect', /\bdisconnect(?:ed|ion)?\b/],
  ['connect_as', /\bconnect[ _-]+as\b/],
  ['manage_routes', /\b(?:manage[ _-]+)?routes?\b/],
  ['browse_data', /\bbrowse[ _-]+data\b/],
  ['sql_builder', /\b(?:sql[ _-]+builder|build[ _-]+query)\b/],
  ['export_csv', /\bexport[ _-]+csv\b/],
  ['export_json', /\bexport[ _-]+json\b/],
  ['savepoint', /\bsavepoints?\b/],
  ['truncate', /\btruncate\b/],
  ['count_rows', /\bcount[ _-]+rows?\b/],
  ['tool.docker', /\bdocker\b/],
  ['tool.profiler', /\bprofiler?\b/],
  ['tool.isql', /\bisql\b/],
  ['tool.binlog_replay', /\bbinlogs?(?:[ _-]+replay)?\b/],
  ['server_host', /\b(?:fleet|topolog(?:y|ies)|routers?|sandboxes|eds[ _-]+pool)\b/],
  ['duplicate', /\blocal[ _-]+clone\b/],
  ['detach', /\bdetach\b/],
  ['rollback', /\broll[ _-]?back\b/],
  ['restore', /\brestore\b/],
  ['backup', /\bbackup\b/],
  ['documentation', /\b(?:documentation|manual|docs)\b/],
  ['properties', /\b(?:properties|details|information)\b/],
  ['security', /\b(?:security|permissions?|privileges?|grants?|roles?|users?)\b/],
  ['transaction', /\btransactions?\b/],
  ['schedule', /\b(?:schedule|jobs?|events?)\b/],
  ['compare', /\b(?:compare|comparison|diff)\b/],
  ['settings', /\b(?:settings?|preferences?|configure|configuration|manage)\b/],
  ['execute', /\b(?:execute|run|start|play)\b/],
  ['terminal', /\b(?:terminal|console|shell|command[ _-]?line|psql)\b/],
  ['script', /\b(?:script|code|sql)\b/],
  ['connect', /\bconnect(?:ion)?\b/],
  ['attach', /\b(?:attach|link)\b/],
  ['delete', /\b(?:delete|remove)\b/],
  ['drop', /\bdrop\b/],
  ['cancel', /\b(?:cancel|abort|stop)\b/],
  ['close', /\b(?:close|exit|quit)\b/],
  ['import', /\b(?:import|upload)\b/],
  ['export', /\b(?:export|download)\b/],
  ['refresh', /\b(?:refresh|reload|rescan|sync)\b/],
  ['search', /\b(?:search|find|locate)\b/],
  ['filter', /\bfilter\b/],
  ['sort', /\bsort\b/],
  ['copy', /\b(?:copy|duplicate|clone)\b/],
  ['rename', /\brename\b/],
  ['alter', /\balter\b/],
  ['edit', /\b(?:edit|modify|update)\b/],
  ['commit', /\bcommit\b/],
  ['save', /\bsave\b/],
  ['undo', /\bundo\b/],
  ['redo', /\bredo\b/],
  ['print', /\bprint\b/],
  ['lock', /\block\b/],
  ['unlock', /\bunlock\b/],
  ['float', /\b(?:float|tear[ _-]?off|undock)\b/],
  ['move', /\b(?:move|reorder)\b/],
  ['new', /\bnew\b/],
  ['create', /\b(?:create|register|add)\b/],
  ['open', /\bopen\b/],
  ['view', /\b(?:view|show|inspect|browse)\b/],
  ['about', /\babout\b/],
  ['help', /\bhelp\b/],
]);

const STATUS_CLASSES = Object.freeze({
  connected: 'fa fa-check-circle',
  disconnected: 'fa fa-circle-o',
  error: 'fa fa-exclamation-circle',
  loading: 'fa fa-spinner fa-spin',
  locked: 'fa fa-lock',
  offline: 'fa fa-minus-circle',
  readonly: 'fa fa-eye',
  running: 'fa fa-play-circle',
  stopped: 'fa fa-stop-circle',
  warning: 'fa fa-exclamation-triangle',
});

const TOOL_CLASSES = Object.freeze({
  dashboard: 'icon-dashboard',
  dataflow: 'icon-erd',
  datapump: 'fa fa-exchange',
  mind_map: 'fa fa-sitemap',
  report: 'fa fa-bar-chart',
  whiteboard: 'fa fa-pencil-square-o',
});

const TAXONOMY_FALLBACKS = Object.freeze([
  ['relation.view.materialized', 'object.materialized_view'],
  ['relation.view', 'object.view'],
  ['relation.column', 'object.column'],
  ['relation.partition', 'object.partition'],
  ['relation.sequence', 'object.sequence'],
  ['relation.table', 'object.table'],
  ['columnar.table', 'object.columnar_table'],
  ['wide_column.table', 'object.wide_column_table'],
  ['access.index', 'object.index'],
  ['constraint.', 'object.constraint'],
  ['routine.procedure', 'object.procedure'],
  ['routine.trigger', 'object.trigger'],
  ['routine.package', 'object.package'],
  ['routine.', 'object.function'],
  ['namespace.keyspace', 'object.keyspace'],
  ['namespace.schema', 'object.schema'],
  ['namespace.', 'object.database'],
  ['security.role', 'object.role'],
  ['security.user', 'object.user'],
  ['security.', 'object.privilege'],
  ['replication.', 'object.replication'],
  ['operation.job', 'object.job'],
  ['operation.event', 'object.event'],
  ['operation.snapshot', 'object.snapshot'],
  ['topology.node', 'object.node'],
  ['topology.', 'object.cluster'],
  ['keyvalue.stream', 'object.stream'],
  ['keyvalue.ttl', 'object.ttl'],
  ['keyvalue.', 'object.key'],
  ['graph.relationship', 'object.relationship'],
  ['graph.node', 'object.node'],
  ['graph.', 'object.graph_projection'],
  ['search.pipeline', 'object.pipeline'],
  ['search.', 'object.index'],
  ['timeseries.measurement', 'object.measurement'],
  ['timeseries.tag', 'object.tag'],
  ['timeseries.', 'object.field'],
  ['vector.collection', 'object.vector_collection'],
  ['vector.', 'object.vector'],
  ['semantic.', 'object.semantic_model'],
  ['storage.filespace', 'object.filespace'],
  ['storage.tablespace', 'object.tablespace'],
]);

const SAFE_CLASS = /^[a-zA-Z0-9_-]+(?:\s+[a-zA-Z0-9_-]+)*$/;
const SAFE_KEY = /^[a-z0-9][a-z0-9._-]*$/;
export const ICON_ASSIGNMENT_SCHEMA = 'cdeadmin.icon-assignments.v1';

function title(value) {
  return String(value).replace(/[._-]+/g, ' ').replace(/\b\w/g, (c)=>c.toUpperCase());
}

function definition(key, category, className, label=title(key.split('.').pop())) {
  return Object.freeze({key, category, kind: 'class', className, label});
}

function componentDefinition(
  key,
  category,
  component,
  label=title(key.split('.').pop()),
  options={}
) {
  return Object.freeze({
    key,
    category,
    kind: 'component',
    component,
    darkComponent: options.darkComponent || null,
    label,
    license: options.license || 'MIT',
    attribution: options.attribution || 'Hugeicons Free Icons 4.3.0',
  });
}

// Drawn for ScratchBird Studio, not taken from Hugeicons.
const ORIGINAL_ACTION_ICONS = new Set(['move_to', 'pin', 'tag']);
const ORIGINAL_OPTIONS = Object.freeze({license: 'PostgreSQL', attribution: 'ScratchBird Software Inc.'});

const BUILTIN_DEFINITIONS = [
  ...ENGINE_IDS.map((id)=>definition(
    `engine.${id}`, ICON_CATEGORIES.ENGINE, `icon-engine-type-${id}`,
    title(id)
  )),
  ...Object.entries(OBJECT_CLASSES).map(([name, className])=>definition(
    `object.${name}`, ICON_CATEGORIES.OBJECT, className
  )),
  componentDefinition(
    'object.blob_filter', ICON_CATEGORIES.OBJECT, FilterIcon, 'BLOB Filter'
  ),
  componentDefinition(
    'object.shadow', ICON_CATEGORIES.OBJECT, CopyIcon, 'Database Shadow'
  ),
  componentDefinition(
    'object.storage_file', ICON_CATEGORIES.OBJECT, SaveIcon, 'Storage File'
  ),
  componentDefinition(
    'object.folder', ICON_CATEGORIES.OBJECT, FolderObjectIcon, 'Folder'
  ),
  componentDefinition(
    'object.notebook', ICON_CATEGORIES.OBJECT, FileAddIcon, 'SQL Notebook'
  ),
  componentDefinition(
    'object.schedule', ICON_CATEGORIES.OBJECT, CalendarClockIcon, 'Schedule & Calendar'
  ),
  componentDefinition(
    'object.setting', ICON_CATEGORIES.OBJECT, SettingsIcon, 'Configuration Setting'
  ),
  componentDefinition(
    'object.session', ICON_CATEGORIES.OBJECT, ConnectAsUserIcon, 'Active Session'
  ),
  componentDefinition(
    'folder.monitoring', ICON_CATEGORIES.OBJECT, StatisticsBarChartIcon, 'Monitoring Folder'
  ),
  componentDefinition(
    'folder.programming', ICON_CATEGORIES.OBJECT, CodeIcon, 'Programming Folder'
  ),
  componentDefinition(
    'folder.security', ICON_CATEGORIES.OBJECT, ShieldUserIcon, 'Security Folder'
  ),
  componentDefinition(
    'folder.system', ICON_CATEGORIES.OBJECT, ServerHostIcon, 'System Folder'
  ),
  componentDefinition(
    'object.dimension', ICON_CATEGORIES.OBJECT, DimensionObjectIcon, 'Dimension'
  ),
  componentDefinition(
    'object.hierarchy', ICON_CATEGORIES.OBJECT, HierarchyObjectIcon, 'Hierarchy'
  ),
  componentDefinition(
    'object.measure', ICON_CATEGORIES.OBJECT, MeasureObjectIcon, 'Measure'
  ),
  componentDefinition(
    'navigation.sidebar', ICON_CATEGORIES.ACTION, NavigationSidebarIcon, 'Left Side Drawer'
  ),
  componentDefinition(
    'view.toolbar', ICON_CATEGORIES.ACTION, ViewToolbarIcon, 'Tabbed-Icon-Bar'
  ),
  componentDefinition(
    'view.status', ICON_CATEGORIES.ACTION, ViewStatusBarIcon, 'Status Bar'
  ),
  componentDefinition(
    'security.lock', ICON_CATEGORIES.ACTION, LockIcon, 'Lock Screen'
  ),
  componentDefinition(
    'help.docs', ICON_CATEGORIES.ACTION, HelpCircleIcon, 'Documentation'
  ),
  componentDefinition(
    'help.info', ICON_CATEGORIES.ACTION, InformationCircleIcon, 'Glossary & Info'
  ),
  componentDefinition(
    'ui.screen_frame', ICON_CATEGORIES.OBJECT, UiScreenFrameIcon, 'Screen Frame'
  ),
  componentDefinition(
    'ui.grid_control', ICON_CATEGORIES.OBJECT, UiGridControlIcon, 'Grid Control'
  ),
  componentDefinition(
    'ui.dropdown_control', ICON_CATEGORIES.OBJECT, UiDropdownControlIcon, 'Dropdown Control'
  ),
  componentDefinition(
    'ui.radio_control', ICON_CATEGORIES.OBJECT, UiRadioControlIcon, 'Radio Control'
  ),
  componentDefinition(
    'ui.tabs_control', ICON_CATEGORIES.OBJECT, UiTabsControlIcon, 'Tabs Control'
  ),
  componentDefinition(
    'ui.region_hotspot', ICON_CATEGORIES.OBJECT, UiRegionHotspotIcon, 'Image Region'
  ),
  componentDefinition(
    'ui.data_binding', ICON_CATEGORIES.ACTION, UiDataBindingIcon, 'Data Binding'
  ),
  componentDefinition(
    'ui.screen_navigation', ICON_CATEGORIES.ACTION, UiScreenNavigationIcon, 'Screen Navigation'
  ),
  componentDefinition(
    'command.default', ICON_CATEGORIES.ACTION, MenuCircleIcon, 'Command'
  ),
  componentDefinition(
    'tool.schema-compare', ICON_CATEGORIES.TOOL, GitCompareIcon, 'Schema Comparison'
  ),
  componentDefinition(
    'tool.schema-diff', ICON_CATEGORIES.TOOL, GitCompareIcon, 'Schema Diff'
  ),
  componentDefinition(
    'tool.docker', ICON_CATEGORIES.TOOL, DockerContainerIcon, 'Docker Containers'
  ),
  componentDefinition(
    'tool.profiler', ICON_CATEGORIES.TOOL, ProfilerStopwatchIcon, 'Profiler'
  ),
  componentDefinition(
    'tool.isql', ICON_CATEGORIES.TOOL, CommandLineIcon, 'External ISQL'
  ),
  componentDefinition(
    'tool.psql', ICON_CATEGORIES.TOOL, CommandLineIcon, 'PSQL Tool'
  ),
  componentDefinition(
    'tool.command-line', ICON_CATEGORIES.TOOL, CommandLineIcon, 'Command Line'
  ),
  componentDefinition(
    'tool.binlog_replay', ICON_CATEGORIES.TOOL, BinlogReplayIcon, 'Binlog Replay'
  ),
  componentDefinition(
    'tool.ai-interface', ICON_CATEGORIES.TOOL, AiDraftSparkleIcon, 'AI Interface'
  ),
  componentDefinition(
    'tool.discovery', ICON_CATEGORIES.TOOL, SearchIcon, 'Discovery Intelligence'
  ),
  componentDefinition(
    'tool.lineage', ICON_CATEGORIES.TOOL, LinkIcon, 'Data Lineage'
  ),
  componentDefinition(
    'tool.quality', ICON_CATEGORIES.TOOL, FilterIcon, 'Data Quality'
  ),
  componentDefinition(
    'tool.contract', ICON_CATEGORIES.TOOL, ShieldUserIcon, 'Data Contract Manager'
  ),
  componentDefinition(
    'tool.etl', ICON_CATEGORIES.TOOL, ArrowAllDirectionIcon, 'ETL Designer'
  ),
  componentDefinition(
    'tool.cdc', ICON_CATEGORIES.TOOL, TransactionIcon, 'CDC Designer'
  ),
  componentDefinition(
    'tool.replication', ICON_CATEGORIES.TOOL, RefreshIcon, 'Replication Topology'
  ),
  componentDefinition(
    'tool.tracing', ICON_CATEGORIES.TOOL, SearchIcon, 'Distributed Tracing'
  ),
  componentDefinition(
    'tool.migration', ICON_CATEGORIES.TOOL, UploadIcon, 'Migration Planning'
  ),
  componentDefinition(
    'tool.api', ICON_CATEGORIES.TOOL, LinkIcon, 'API Designer'
  ),
  componentDefinition(
    'tool.ml-vector', ICON_CATEGORIES.TOOL, SearchIcon, 'ML / Vector Tooling'
  ),
  componentDefinition(
    'tool.ai', ICON_CATEGORIES.TOOL, CommandLineIcon, 'AI Database Assistant'
  ),
  ...Object.entries(ACTION_COMPONENTS).map(([name, component])=>componentDefinition(
    `action.${name}`, ICON_CATEGORIES.ACTION, component, undefined,
    ORIGINAL_ACTION_ICONS.has(name) ? ORIGINAL_OPTIONS : {}
  )),
  ...Object.entries(STATUS_CLASSES).map(([name, className])=>definition(
    `status.${name}`, ICON_CATEGORIES.STATUS, className
  )),
  ...Object.entries(TOOL_CLASSES).map(([name, className])=>definition(
    `tool.${name}`, ICON_CATEGORIES.TOOL, className
  )),
  componentDefinition(
    'tool.data-explorer', ICON_CATEGORIES.TOOL, EyeIcon, 'Data Explorer'
  ),
  // The seven module launcher icons (owner direction 2026-12-02; the glyphs of the approved module mock-ups).
  componentDefinition(
    'tool.module-data-engine-manager', ICON_CATEGORIES.TOOL, DataEngineManagerModuleIcon, 'Data & Engine Manager', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-analytics', ICON_CATEGORIES.TOOL, AnalyticsModuleIcon, 'Analytics', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-project-manager', ICON_CATEGORIES.TOOL, ProjectManagerModuleIcon, 'Project Manager', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-health-reporter', ICON_CATEGORIES.TOOL, HealthReporterModuleIcon, 'Health Reporter', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-reporting', ICON_CATEGORIES.TOOL, ReportingModuleIcon, 'Reporting', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-data-developer', ICON_CATEGORIES.TOOL, DataDeveloperModuleIcon, 'Data Developer', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.module-design-planning', ICON_CATEGORIES.TOOL, DesignPlanningModuleIcon, 'Design & Planning', ORIGINAL_OPTIONS
  ),
  componentDefinition(
    'tool.project-explorer', ICON_CATEGORIES.TOOL, FileAddIcon, 'Project Explorer'
  ),
  componentDefinition(
    'object.cube', ICON_CATEGORIES.OBJECT, DatabaseAddIcon, 'Cube'
  ),
  componentDefinition(
    'tool.cube', ICON_CATEGORIES.TOOL, DatabaseAddIcon, 'Cube Designer'
  ),
  componentDefinition(
    'tool.bi', ICON_CATEGORIES.TOOL, SortIcon, 'BI Questions & Dashboards'
  ),
  componentDefinition(
    'tool.screen-mesh', ICON_CATEGORIES.TOOL, EditIcon, 'Screen Mesh Designer'
  ),
  componentDefinition(
    'tool.erd', ICON_CATEGORIES.TOOL, ArrowAllDirectionIcon, 'Diagram Designer'
  ),
  componentDefinition(
    'tool.search', ICON_CATEGORIES.TOOL, SearchIcon, 'Discovery Search'
  ),
  componentDefinition(
    'tool.query', ICON_CATEGORIES.TOOL, CodeIcon, 'Query Tool'
  ),
  componentDefinition(
    'tool.scratchrobin',
    ICON_CATEGORIES.TOOL,
    SBStudioIcon,
    'ScratchBird Studio Home',
    {
      darkComponent: SBStudioDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  componentDefinition(
    'brand.scratchrobin',
    ICON_CATEGORIES.BRAND,
    SBStudioIcon,
    'ScratchBird Studio',
    {
      darkComponent: SBStudioDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  componentDefinition(
    'brand.scratchbird',
    ICON_CATEGORIES.BRAND,
    ScratchBirdBrandIcon,
    'ScratchBird Engine',
    {
      darkComponent: ScratchBirdBrandDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  componentDefinition(
    'brand.scratchweaver',
    ICON_CATEGORIES.BRAND,
    ScratchWeaverBrandIcon,
    'ScratchBird Collaboration',
    {
      darkComponent: ScratchWeaverBrandDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  componentDefinition(
    'brand.ddn',
    ICON_CATEGORIES.BRAND,
    DdnBrandIcon,
    'Diagram Design Notation',
    {
      darkComponent: DdnBrandDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  componentDefinition(
    'brand.opensource',
    ICON_CATEGORIES.BRAND,
    OpenSourceBrandIcon,
    'Open Source',
    {
      darkComponent: OpenSourceBrandDarkIcon,
      license: 'PostgreSQL',
      attribution: 'ScratchBird Software Inc.',
    }
  ),
  ...Object.values(TIB_THREE_TONE_COMPONENTS).map((entry) =>
    componentDefinition(
      entry.key,
      ICON_CATEGORIES.ACTION,
      entry.component,
      entry.label,
      {
        license: 'PostgreSQL',
        attribution: 'ScratchBird Software Inc.',
      }
    )
  ),
];

const builtins = new Map(BUILTIN_DEFINITIONS.map((item)=>[item.key, item]));
const providerDefinitions = new Map();

function normalizeDefinition(input) {
  const key = String(input?.key ?? '').trim().toLowerCase();
  if(!SAFE_KEY.test(key)) {
    throw new TypeError('Icon key must contain only lowercase semantic segments.');
  }
  const category = String(input.category ?? key.split('.')[0]);
  if(!Object.values(ICON_CATEGORIES).includes(category)) {
    throw new TypeError(`Unknown icon category: ${category}`);
  }
  const kind = input.svgUrl ? 'svg' : 'class';
  const className = String(input.className ?? '').trim();
  const svgUrl = String(input.svgUrl ?? '').trim();
  if(kind === 'class' && (!className || !SAFE_CLASS.test(className))) {
    throw new TypeError('Class icon definitions require safe CSS class names.');
  }
  if(kind === 'svg' && !svgUrl) {
    throw new TypeError('SVG icon definitions require a URL.');
  }
  if(kind === 'svg' && !/^(?:\/|https:\/\/)/.test(svgUrl)) {
    throw new TypeError('SVG icon URLs must use an application or HTTPS URL.');
  }
  return Object.freeze({
    key,
    category,
    kind,
    className,
    svgUrl,
    label: String(input.label ?? title(key.split('.').pop())),
    license: String(input.license ?? ''),
    attribution: String(input.attribution ?? ''),
    providerId: String(input.providerId ?? ''),
  });
}

export function registerIconDefinition(input) {
  const item = normalizeDefinition(input);
  if(builtins.has(item.key) || providerDefinitions.has(item.key)) {
    throw new Error(`Icon key is already registered: ${item.key}`);
  }
  providerDefinitions.set(item.key, item);
  return ()=>providerDefinitions.delete(item.key);
}

export function normalizeIconAssignments(input={}) {
  let candidate = input;
  if(typeof candidate === 'string') {
    try {
      candidate = JSON.parse(candidate || '{}');
    } catch {
      return Object.freeze({});
    }
  }
  if(candidate?.schema === ICON_ASSIGNMENT_SCHEMA) {
    candidate = candidate.assignments;
  }
  if(!candidate || Array.isArray(candidate) || typeof candidate !== 'object') {
    return Object.freeze({});
  }
  const assignments = {};
  Object.entries(candidate).forEach(([source, target]) => {
    const normalizedSource = String(source).trim().toLowerCase();
    const normalizedTarget = String(target).trim().toLowerCase();
    if(SAFE_KEY.test(normalizedSource) && SAFE_KEY.test(normalizedTarget) &&
        normalizedSource !== normalizedTarget) {
      assignments[normalizedSource] = normalizedTarget;
    }
  });
  return Object.freeze(assignments);
}

export function mergeIconAssignments(...layers) {
  return Object.freeze(Object.assign({}, ...layers.map(normalizeIconAssignments)));
}

export function createIconAssignmentDocument(assignments={}) {
  return Object.freeze({
    schema: ICON_ASSIGNMENT_SCHEMA,
    assignments: normalizeIconAssignments(assignments),
  });
}

function assignedIconKey(iconKey, input) {
  const assignments = normalizeIconAssignments(input);
  let key = String(iconKey ?? '').trim().toLowerCase();
  const visited = new Set();
  while(assignments[key] && !visited.has(key)) {
    visited.add(key);
    key = assignments[key];
  }
  return key;
}

function familyFallback(key) {
  const match = TAXONOMY_FALLBACKS.find(([prefix])=>key.startsWith(prefix));
  if(match) return builtins.get(match[1]);
  if(key.startsWith('action.') || key.startsWith('command.')) {
    return builtins.get('command.default');
  }
  return builtins.get('object.unknown');
}

export function resolveIconDefinition(iconKey, options={}) {
  let key = assignedIconKey(iconKey, options.assignments);
  if(providerDefinitions.has(key)) return providerDefinitions.get(key);
  if(builtins.has(key)) return builtins.get(key);

  if(key.startsWith('operation.')) {
    const composed = composeOperationDefinition(key, (baseKey)=>resolveIconDefinition(baseKey), ICON_CATEGORIES.ACTION);
    if(composed) return composed;
  }

  if(key.startsWith('tib.')) {
    const tibSemanticKey = `tib.${key.slice(4).replace(/\.svg$/, '').replace(/-/g, '_')}`;
    if(providerDefinitions.has(tibSemanticKey)) return providerDefinitions.get(tibSemanticKey);
    if(builtins.has(tibSemanticKey)) return builtins.get(tibSemanticKey);
  }

  // Provider object kinds use hyphens; the semantic icon registry uses
  // underscores. Preserve exact registered overrides before normalizing.
  if(key.startsWith('object.')) {
    const semanticKey = `object.${key.slice(7).replace(/-/g, '_')}`;
    const assignedSemanticKey = assignedIconKey(semanticKey, options.assignments);
    if(assignedSemanticKey !== semanticKey && assignedSemanticKey !== key) {
      return resolveIconDefinition(assignedSemanticKey, {...options, assignments: undefined});
    }
    if(providerDefinitions.has(semanticKey)) return providerDefinitions.get(semanticKey);
    if(builtins.has(semanticKey)) return builtins.get(semanticKey);
  }

  if(SAFE_CLASS.test(key) && (key.startsWith('icon-') || key.startsWith('fa '))) {
    return Object.freeze({
      key: `legacy.${key.replace(/\s+/g, '.')}`,
      category: options.category ?? ICON_CATEGORIES.OBJECT,
      kind: 'class',
      className: key,
      label: String(options.label ?? title(key)),
      legacy: true,
    });
  }

  if(!key.includes('.')) {
    const objectKey = `object.${key.replace(/-/g, '_')}`;
    if(builtins.has(objectKey)) return builtins.get(objectKey);
  }
  if(key.startsWith('engine.') && SAFE_KEY.test(key)) {
    return definition(key, ICON_CATEGORIES.ENGINE,
      `icon-engine-type-${key.slice(7)}`);
  }
  return familyFallback(key || 'object.unknown');
}

export function listIconDefinitions({category}={}) {
  return Object.freeze([...builtins.values(), ...providerDefinitions.values()]
    .filter((item)=>!category || item.category === category));
}

export function semanticObjectIconKey(objectType) {
  const normalized = String(objectType ?? 'unknown').trim().toLowerCase()
    .replace(/^coll-/, '').replace(/-/g, '_');
  return builtins.has(`object.${normalized}`) ?
    `object.${normalized}` : `object.${normalized || 'unknown'}`;
}

export function semanticEngineIconKey(engineId) {
  return `engine.${String(engineId ?? '').trim().toLowerCase()}`;
}

export function inferActionIconKey(action={}) {
  if(action.iconKey) return action.iconKey;
  const source = [action.id, action.name, action.label, action.description]
    .filter(Boolean).join(' ').toLowerCase().replace(/[^a-z0-9]+/g, ' ');
  const match = ACTION_INFERENCE.find(([, pattern])=>pattern.test(source));
  if(!match) return '';
  return match[0].includes('.') ? match[0] : `action.${match[0]}`;
}

export function resolveSectionIconKey(sectionKey, titleOrEngine='') {
  const raw = String(sectionKey ?? '').trim().toLowerCase();
  const extra = String(titleOrEngine ?? '').trim().toLowerCase();
  if (raw === 'connection') return 'action.connect';
  if (raw === 'authentication' || raw === 'auth') return 'action.security';
  if (raw === 'ssl/tls' || raw === 'ssl' || raw === 'tls') return 'action.lock';
  if (raw === 'advanced' || raw === 'options') return 'action.settings';
  if (raw === 'tags') return 'action.section_tags';
  if (raw === 'engine') {
    const engMatch = ENGINE_IDS.find(
      (id) => extra === id || extra.replace(/[^a-z0-9]+/g, '_') === id || extra.startsWith(id)
    );
    return engMatch ? `engine.${engMatch}` : 'action.layers';
  }
  const directEngine = ENGINE_IDS.find((id) => raw === id);
  if (directEngine) return `engine.${directEngine}`;
  if (raw === 'general' || raw === 'properties' || raw === 'summary' || raw === 'state') {
    return 'action.properties';
  }
  if (raw === 'columns' || raw === 'fields') return 'action.section_columns';
  if (raw === 'constraints' || raw === 'checks') return 'action.section_constraints';
  if (raw === 'indexes' || raw === 'keys') return 'action.section_indexes';
  if (raw === 'triggers' || raw === 'events') return 'action.send_review';
  if (raw === 'grants' || raw === 'privileges' || raw === 'security') return 'action.security';
  if (raw === 'comments' || raw === 'notes') return 'action.section_comments';
  if (
    raw === 'sql' ||
    raw === 'ddl' ||
    raw === 'definition' ||
    raw === 'calculations' ||
    raw === 'code'
  ) {
    return 'action.sql_preview';
  }
  if (raw === 'dependencies') return 'action.dependencies';
  if (raw === 'dependents') return 'action.dependents';
  if (raw === 'statistics') return 'action.statistics';
  if (raw === 'operations') return 'action.section_operations';
  if (raw === 'data') return 'action.open';
  if (raw === 'parameters') return 'action.fetch_limits';
  if (raw === 'files') return 'action.save';
  return 'action.layers';
}
