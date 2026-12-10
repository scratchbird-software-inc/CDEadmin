import type { ModelSnapshot, Ref, SceneItem } from '@ddn/types';
export type Effect = 'show' | 'hide' | 'highlight' | 'dim' | 'flow';
export interface PlanAction {
    readonly effect: Effect;
    readonly target: Ref;
    readonly color?: string;
}
export interface PlanStep {
    readonly caption?: string;
    readonly duration: number;
    readonly actions: readonly PlanAction[];
}
export interface Plan {
    readonly name: string;
    readonly view: Ref;
    readonly steps: readonly PlanStep[]; /** Each connector's two ends (keys), so a connector hides with either end. */
    readonly ends?: ReadonlyMap<string, readonly [string, string]>;
}
export declare const highlightColor = "#f59e0b";
/** Every animation in the workarea: DDNA animations, then each view's own trace. */
export declare function plansOf(snapshot: ModelSnapshot): Plan[];
/** Which targets are hidden at `step` (1-based; 0 hides nothing). */
export declare function hiddenAt(plan: Plan, step: number): Set<string>;
/** The scene drawn at `step` of `plan`. Items of other views are unchanged. */
export declare function applyStep(items: readonly SceneItem[], plan: Plan, step: number): SceneItem[];
