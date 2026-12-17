/**
 * dmaic.project@1 (catalogue C060): the placing, the checks and the figures of one DMAIC project record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: five phases (a container each, with x_dmaic.phase and an optional review gate), the entries written
 * inside them (objects, each with an optional x_dmaic.note and kind, and on a measure entry a baseline, a target and a unit). Nothing is computed:
 * the baseline and the target are shown as written. The rules are in standard/codex/DMAIC-RULES.md.
 */
export type DmaicPhase = 'define' | 'measure' | 'analyze' | 'improve' | 'control';
/** The five phases, in the order of the project: Define, Measure, Analyze, Improve, Control. */
export declare const DMAIC_PHASES: readonly DmaicPhase[];
export type DmaicKind = 'artifact' | 'measure' | 'analysis' | 'action' | 'evidence';
export declare const DMAIC_KINDS: readonly DmaicKind[];
export type DmaicGate = 'open' | 'passed';
export interface DmaicContainerInput {
    readonly key: string;
    readonly title: string;
    readonly phase?: unknown;
    readonly gate?: unknown;
    readonly gateNote?: unknown;
    readonly members: readonly string[];
}
export interface DmaicEntryInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
    readonly kind?: unknown;
    readonly baseline?: unknown;
    readonly target?: unknown;
    readonly unit?: unknown;
}
/** `incomplete` marks something that is only missing (a phase name): a warning while the file is a draft, an error in a review. */
export interface DmaicIssue {
    readonly code: 'DDN-DMAIC-PHASE' | 'DDN-DMAIC-EMPTY' | 'DDN-DMAIC-ORDER' | 'DDN-DMAIC-NUMBER' | 'DDN-DMAIC-EVIDENCE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface DmaicEntry {
    readonly key: string;
    readonly title: string;
    /** The note as written (trimmed), or '' when none. */
    readonly note: string;
    /** The kind, or '' when none (or not one of the five). */
    readonly kind: DmaicKind | '';
    /** Measure entries only: the numbers as written, when they are numbers, and the unit (trimmed), '' when none. */
    readonly baseline?: number;
    readonly target?: number;
    readonly unit: string;
}
export interface DmaicPhaseResult {
    readonly phase: DmaicPhase;
    /** The entries in the order written (the entries of every container that names this phase, in the order those containers are written). */
    readonly entries: readonly DmaicEntry[];
    /** The review at the end of the phase. Open unless the first container of the phase says passed. The gate of Control is not read (always open). */
    readonly gate: DmaicGate;
    readonly gateNote: string;
}
export interface DmaicResult {
    /** Always five, in the order of the project. */
    readonly phases: readonly DmaicPhaseResult[];
    /** Entries that are in no phase, in the order written: they are listed under the picture. */
    readonly unplaced: readonly DmaicEntry[];
    readonly issues: readonly DmaicIssue[];
}
/** A number as written by the author: a finite number (a text such as "12" is not one). */
export declare const dmaicNumber: (value: unknown) => number | undefined;
/** The phase titles. */
export declare function dmaicPhaseTitle(phase: DmaicPhase): string;
/** A number as the drawing writes it: the shortest decimal that reads back as the same number, no thousands separators. */
export declare const dmaicFigure: (value: number) => string;
/** The text of a measure entry: "12.5 -> 8 min", "Baseline 12.5 min" or "Target 8 min", with the unit after the numbers; '' when it has no number. */
export declare function dmaicMeasureText(entry: Pick<DmaicEntry, 'baseline' | 'target' | 'unit'>): string;
export declare function computeDmaic(containers: readonly DmaicContainerInput[], entries: readonly DmaicEntryInput[]): DmaicResult;
