/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

export {Button, IconButton} from './primitives/Button';
export {NumberField, SecretField, TextArea, TextField} from './primitives/Field';
export {Checkbox, Select, Switch} from './primitives/Choice';
export {
  Box,
  Divider,
  Grid,
  Link,
  Panel,
  ScrollArea,
  Stack,
} from './primitives/Layout';
export {Dialog} from './overlays/Dialog';
export {
  UncommittedWorkDialog,
  promptAbandonUncommittedWork,
} from './overlays/UncommittedWorkDialog';
export {ScratchScrollArea} from './base/ScratchScrollArea';
export {ScratchAlertDialog, ScratchPopoverPalette} from './base/ScratchOverlays';
export {
  ScratchBranchedTree,
  DEFAULT_BRANCHED_TREE_OPTIONS,
  computeBranchedTreeGeometry,
  readBranchedTreePreferences,
  writeBranchedTreePreferences,
} from './navigation/ScratchBranchedTree';
export {
  ScratchRecordsTable,
  ScratchFilterTable,
  ScratchDiffTable,
} from './data/beautiful';
export {default as UnifiedDataGrid} from './data/UnifiedDataGrid';
export {DiffDataGrid, normalizeDiffKind} from './data/DiffDataGrid';
export {
  DEFAULT_QUERY_LIMITS,
  QueryExecutionToolbarCluster,
  QueryStepStatusFooter,
  readDefaultQueryLimits,
  resolveQueryEngineCapabilities,
  sliceRowsForStep,
  useQueryExecutionController,
  writeDefaultQueryLimits,
} from './query';
export {StatusBadge} from './status/StatusBadge';
export {StatusMark} from './status/StatusMark';
export {
  MODES as USER_DASHBOARD_MODES, STANDARD_TILES as USER_DASHBOARD_TILES,
  UserDashboard, UserDashboardClient, UserDashboardHost, connectionsHealth,
  reduceMode as reduceDashboardMode, startMode as dashboardStartMode,
  tileView as dashboardTileView, validateTile as validateDashboardTile,
  visibleTiles as visibleDashboardTiles,
} from './user_dashboard';
export {
  FLAG_IDS, STATE_IDS, TONES, countStates, flagMark, isState, normaliseState,
  rollUp, statusMark, unknownTime,
} from './status/statusVocabulary';
export {EmptyState} from './feedback/EmptyState';
export {ProgressOverlay} from './feedback/ProgressOverlay';
export {SafeText} from './feedback/SafeText';
export {
  DESIGN_SYSTEM_IMPLEMENTATIONS,
  designSystemComponent,
  AboutDialog,
  AssetPicker,
  Badge,
  Banner,
  Breadcrumbs,
  CodeEditor,
  ColorPicker,
  ColumnPicker,
  ComboBox,
  CommandPalette,
  ConnectionSelector,
  CredentialsDialog,
  DataGrid,
  DateField,
  Drawer,
  DropZone,
  DurationField,
  DestructiveConfirmationDialog,
  EnvironmentIndicator,
  FilePickerButton,
  FontPicker,
  FormSection,
  GraphSurface,
  InspectorSection,
  KeyboardShortcutHint,
  ListRow,
  Menu,
  MultiSelect,
  Pagination,
  PasswordStrength,
  Popover,
  PreferencesSurface,
  ProgressBar,
  Radio,
  ResourcePicker,
  SearchField,
  SegmentedControl,
  SimpleInputDialog,
  Skeleton,
  Slider,
  SplitButton,
  Splitter,
  StatusBar,
  StatusDot,
  Tab,
  TimeField,
  Toast,
  ToggleSwitch,
  Toolbar,
  ToolboxItem,
  Tooltip,
  TreeRow,
  UnitNumberField,
  UnsavedChangesDialog,
  ValidationMessage,
  Wizard,
} from './components';
export {WorkspaceHost, createWorkspaceHost} from './workspace/WorkspaceHost';
export {WorkspaceTransferClient} from './workspace/WorkspaceTransferClient';
export {SurfaceHost} from './workspace/SurfaceHost';
export {default as DataEditSurface} from './surfaces/DataEditSurface';
export {default as SqlEditorSurface, SQL_SURFACE_VIEWS} from './surfaces/SqlEditorSurface';
export {default as SurfaceExportDialog} from './surfaces/SurfaceExportDialog';
export {
  ProjectAssetClient,
  ProjectAssetClientError,
} from './projects/ProjectAssetClient';
export {
  CommandError,
  CommandRegistry,
  COMMAND_SCHEMA,
  MACRO_SCHEMA,
  commandRegistry,
  createCommandDescriptor,
} from './commands/CommandRegistry';
export {
  T_ACTION_SCHEMA,
  T_ACTION_STATUS,
  T_ACTION_TARGET_KIND,
  TActionsRegistry,
  createTAction,
  t_actions,
  useLocaleRevision,
  useTActions,
} from './actions/t_actions';
export {
  MenuBindingRegistry,
  MenuStructureRegistry,
  ProjectTopMenuRegistry,
  CDEADMIN_MENU_STRUCTURE,
  MENU_CUSTOMIZATION_SCHEMA,
  PROJECT_MINIMAL_MENUS,
  PROJECT_TOP_MENU_INDICES,
  PROVISIONAL_MENU_STRUCTURE,
  assertUnsignedMenuIndex,
  createMenuCustomizationDocument,
  menuBindingRegistry,
  menuStructureRegistry,
  normalizeMenuCustomizations,
  projectTopMenuRegistry,
  sortProjectMenuItems,
} from './commands/MenuStructure';
export {ShortcutRegistry, shortcutRegistry} from './commands/ShortcutRegistry';
export {ProjectExplorer} from './projects/ProjectExplorer';
export {
  PRESENTATION_PROFILE_IDS,
  PRESENTATION_PROFILES,
  ACCESSIBILITY_SAFE_MODE_STORAGE_KEY,
  contrastRatio,
  presentationCssVariables,
  presentationThemeOverrides,
  readAccessibilitySafeMode,
  resolvePresentation,
  safeModePreferences,
  writeAccessibilitySafeMode,
} from './foundations/presentation';
export {
  COMPONENT_CONTRACTS,
  DESIGN_SYSTEM_COMPONENTS,
  MENU_TAXONOMY,
  MODULE_MANIFEST_SCHEMA,
  SCREEN_SPEC_SCHEMA,
  STANDARD_SHORTCUTS,
  STANDARD_DIALOGS,
  STATE_TAXONOMY,
  SVG_REFERENCE_MANIFEST,
  ZERO_GREY_TOKENS,
  componentContract,
  designTokens,
} from './foundations/tokens';
export {
  DDNDesignerSurface,
  DDNViewerSurface,
} from './integrations/ddn';
export * from './icons';
export * from './platform';
export * from './shell';
export * from './customization';
export * from './modules/schema_compare';
export * from './modules/lineage';
export * from './modules/quality';
export * from './modules/data_contract';
export * from './modules/etl';
export * from './modules/cdc';
export * from './modules/replication';
export * from './modules/tracing';
export * from './modules/migration';
export * from './modules/api';
export * from './modules/ml_vector';
export {
  AI_ASSET_SCHEMA, AI_ASSET_TYPE, AI_EVIDENCE_CLASSES, AI_MODES, AI_MODULE_ID,
  AI_OUTPUT_TYPES, AI_SERVICE_ID, AI_STATES, AIAdapterRegistry, AIService,
  AIWorkspace, AINavigator, aiAssetRequest, aiInspector, aiModuleDefinition,
  createAIContent, registerAIModule, serializeAIContent,
} from './modules/ai';
export * from './specifications/ai_discovery_zero_grey';
export * from './modules/ai_interface';
export * from './qa';
