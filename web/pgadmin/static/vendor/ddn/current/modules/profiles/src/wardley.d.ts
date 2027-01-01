/**
 * wardley.map@1 (catalogue C021): the needs, the components, the dependencies, the movements and the checks of one Wardley map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: user needs and components (objects, x_wardley.kind need or component) with an evolution from 0 to 1 and, for a component, an optional visibility from 0 to 1;
 * dependencies (assoc connectors from the thing that needs to the thing needed) and movements (an assoc connector from a component to itself with the evolution it moves to). The only derived values are the
 * height of a component that has no written visibility (from the depth of the dependencies), the stage words are never derived and the caption. It never recommends anything and never says that a position proves maturity.
 * The rules, the order of the lists and the bounds are in standard/codex/WARDLEY-MAP-RULES.md.
 */
export interface WardleyObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly evolution?: unknown;
    readonly visibility?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface WardleyLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly target?: unknown;
    readonly note?: unknown;
}
export type WardleyCode = 'SBN-WARDLEY-KIND' | 'SBN-WARDLEY-TITLE' | 'SBN-WARDLEY-VALUE' | 'SBN-WARDLEY-LINK' | 'SBN-WARDLEY-CYCLE' | 'SBN-WARDLEY-MOVEMENT' | 'SBN-WARDLEY-OUTSIDE' | 'SBN-WARDLEY-ALONE' | 'SBN-WARDLEY-SAME-PLACE' | 'SBN-WARDLEY-LIMIT' | 'SBN-WARDLEY-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface WardleyIssue {
    readonly code: WardleyCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface WardleyItem {
    readonly index: number;
    readonly key: string;
    readonly kind: 'need' | 'component';
    readonly title: string;
    readonly note: string;
    /** The evolution in whole thousandths, undefined when it is not written or does not read. */
    readonly evolution: number | undefined;
    readonly evolutionText: string;
    /** The height in whole thousandths: 1000 for a need, the written visibility or the one worked out from the depth for a component. */
    readonly height: number;
    readonly heightText: string;
    readonly heightFrom: 'top' | 'written' | 'depth';
    readonly level: number;
}
export interface WardleyDependency {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly cycle: boolean;
    readonly note: string;
}
export interface WardleyMovement {
    readonly key: string;
    readonly item: number;
    readonly target: number;
    readonly targetText: string;
    readonly note: string;
}
export interface WardleyResult {
    readonly needs: readonly WardleyItem[];
    readonly components: readonly WardleyItem[];
    /** Needs then components, indexed by `index` (dependencies and movements point into this list). */
    readonly items: readonly WardleyItem[];
    readonly dependencies: readonly WardleyDependency[];
    readonly movements: readonly WardleyMovement[];
    /** The deepest level of the components (0 when there is none). */
    readonly levels: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly WardleyIssue[];
}
export declare const WARDLEY_MAX_NEEDS = 12, WARDLEY_MAX_COMPONENTS = 60;
/** A number from 0 to 1 with at most three decimals, as whole thousandths; undefined when it does not read (a number or a text, no sign, no exponent). */
export declare function wardleyThousandths(v: unknown): number | undefined;
/** Thousandths as drawn, with the trailing zeros left off: 1000 is 1, 500 is 0.5, 250 is 0.25, 0 is 0. */
export declare const wardleyNumber: (t: number) => string;
/** The height of the component at level k of L levels (1 is the level under the needs): 1 - k / (L + 1) in thousandths, a half rounded up, by whole-number arithmetic. */
export declare const wardleyDepthHeight: (k: number, levels: number) => number;
export declare const wardleyCaption: (needs: number, components: number, dependencies: number, movements: number) => string;
export declare function computeWardley(objectsIn: readonly WardleyObjectInput[], linksIn: readonly WardleyLinkInput[]): WardleyResult;
