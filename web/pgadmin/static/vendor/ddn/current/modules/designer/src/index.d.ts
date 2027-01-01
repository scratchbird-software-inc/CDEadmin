export { createStandardDialog, colourField } from './dialogs.js';
export { parsePresetPack, serializePresetPack } from './presets.js';
import type { Viewer, Designer, DesignerOptions } from '@sbn/types/browser';
export declare function createDesigner(viewer: Viewer, options: DesignerOptions): Designer;
