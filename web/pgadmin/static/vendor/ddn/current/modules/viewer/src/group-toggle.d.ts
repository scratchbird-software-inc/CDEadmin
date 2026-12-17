import type { Json } from '@ddn/types';
import type { SceneItem } from '@ddn/types';
import './messages-toggle-en.js';
/**
 * Opening and closing the groups of a gantt chart in a viewer (rendering-grid.md, 14.10). It loads the first time a group is drawn, not with the viewer's startup.
 * The state is the viewer's own and is never written to the file: for each view, the groups a person opened and the groups a person closed.
 */
export type GroupState = Record<string, Record<string, Json>>;
/** Put the controls of one drawn item (the marker of each group row) into its element, and listen once on the drawing for a click or Enter or Space on one. */
export declare function controls(svg: SVGSVGElement, item: Element, scene: SceneItem, state: GroupState, redraw: () => void): void;
