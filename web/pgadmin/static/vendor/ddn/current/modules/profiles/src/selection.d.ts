import type { Diagnostic, Json, Ref } from '../../types/src/core.js';
/**
 * View selection rules (item 1.13). One evaluator serves the verifier and the
 * renderer so both see the same items. A rule picks items by role, by eq/in
 * conditions on their own properties and by bounded traversal of connectors; it
 * describes which items a view shows and is re-evaluated on every resolution.
 */
export declare const SELECTION_MAX_DEPTH = 8, SELECTION_MAX_ITEMS = 10000;
export interface SelectableRecord {
    readonly file: string;
    readonly owner: string;
    readonly record: Readonly<Record<string, unknown>>;
    readonly ref: Ref;
}
export type SelectionResolver<T> = (reference: Json | undefined, from: T) => T | undefined;
type Value = unknown;
export interface SelectionOutcome<T> {
    ruled: boolean;
    items: T[];
    diagnostics: Diagnostic[];
}
/** The rule fields of a view: its own, or those of the named rule it uses. */
export declare function selectionSpec<T extends SelectableRecord>(view: T, resolve: SelectionResolver<T>, diagnostics: Diagnostic[]): Readonly<Record<string, Value>> | undefined;
/**
 * Items picked by the view's rule, in model order. `ruled` is false when the
 * view has no rule, so callers keep their explicit-only behaviour unchanged.
 */
export declare function ruleItems<T extends SelectableRecord>(view: T, records: readonly T[], resolve: SelectionResolver<T>, knownKey?: (key: string) => boolean): SelectionOutcome<T>;
/**
 * Connectors shown under selection.relations between_selected (the default):
 * those not already selected, not excluded, whose ends are all shown and
 * whose type the view's profile admits. A binds connector is shown only when a
 * view places it (item 1.1).
 */
export declare function connectorsBetween<T extends SelectableRecord>(view: T, records: readonly T[], selected: ReadonlySet<string>, excluded: ReadonlySet<string>, resolve: SelectionResolver<T>, admits: (role: string) => boolean): T[];
/** selection.relations none: drop every connector from the view. */
export declare const showsNoConnectors: (view: SelectableRecord) => boolean;
export declare const selectionKey: (r: SelectableRecord) => string;
/** A connector with exactly one end shown in a view (item 1.14). */
export interface Continuation<T> {
    relation: T;
    shown: T;
    far: T;
    shownEnd: 0 | 1;
}
/**
 * Connectors drawn as continuation markers under selection.continuations show:
 * two-ended (placed or not), not excluded, not binds, type admitted by the view's
 * profile, with exactly one end shown. Model order.
 */
export declare function continuationConnectors<T extends SelectableRecord>(view: T, records: readonly T[], selected: ReadonlySet<string>, excluded: ReadonlySet<string>, resolve: SelectionResolver<T>, admits: (role: string) => boolean): Continuation<T>[];
export {};
