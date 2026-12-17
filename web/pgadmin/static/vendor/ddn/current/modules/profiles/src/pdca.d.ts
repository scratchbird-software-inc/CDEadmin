/**
 * pdca.cycle@1 (catalogue C059): the placing, the checks and the figures of one turn of a PDCA or PDSA cycle, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: four stages (a container each, with x_pdca.stage), the entries written inside them (objects, each with
 * an optional x_pdca.note, and in the Check stage a measure, a target, an observed value and a direction, in the Act stage a decision). The only derived
 * value is met or not met for a Check entry that has both numbers. The rules are in standard/codex/PDCA-RULES.md.
 */
export type PdcaStage = 'plan' | 'do' | 'check' | 'act';
/** The four stages, in the order of the loop: Plan, Do, Check (Study), Act. */
export declare const PDCA_STAGES: readonly PdcaStage[];
export declare const PDCA_DECISIONS: readonly string[];
export type PdcaVariant = 'pdca' | 'pdsa';
export interface PdcaContainerInput {
    readonly key: string;
    readonly title: string;
    readonly stage?: unknown;
    readonly members: readonly string[];
}
export interface PdcaEntryInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
    readonly measure?: unknown;
    readonly target?: unknown;
    readonly observed?: unknown;
    readonly direction?: unknown;
    readonly decision?: unknown;
}
/** `incomplete` marks something that is only missing (a stage name): a warning while the file is a draft, an error in a review. */
export interface PdcaIssue {
    readonly code: 'DDN-PDCA-STAGE' | 'DDN-PDCA-EMPTY' | 'DDN-PDCA-MEASURE' | 'DDN-PDCA-NUMBER' | 'DDN-PDCA-DECISION';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface PdcaEntry {
    readonly key: string;
    readonly title: string;
    /** The note as written (trimmed), or '' when none. */
    readonly note: string;
    /** Check stage only: the measure as written (trimmed), '' when none. */
    readonly measure: string;
    /** Check stage only: the numbers, when they are numbers. */
    readonly target?: number;
    readonly observed?: number;
    readonly direction: 'higher' | 'lower';
    /** Check stage only, and only when both numbers are present: the one derived mark. */
    readonly verdict?: 'met' | 'not met';
    /** Act stage only: the decision word as written (trimmed), '' when none. */
    readonly decision: string;
}
export interface PdcaStageResult {
    readonly stage: PdcaStage; /** The entries in the order written (the entries of every container that names this stage, in the order those containers are written). */
    readonly entries: readonly PdcaEntry[];
}
export interface PdcaResult {
    /** Always four, in the order of the loop. */
    readonly stages: readonly PdcaStageResult[];
    /** Entries that are in no stage, in the order written: they are listed under the picture. */
    readonly unplaced: readonly PdcaEntry[];
    readonly issues: readonly PdcaIssue[];
}
/** A number as written by the author: a finite number (a text such as "80" is not one). */
export declare const pdcaNumber: (value: unknown) => number | undefined;
/** The stage titles: the third is Check, or Study in a PDSA cycle. */
export declare function pdcaStageTitle(stage: PdcaStage, variant: PdcaVariant): string;
/** The mark of a Check entry: observed against target in the direction that is better. */
export declare function pdcaVerdict(target: number, observed: number, direction: 'higher' | 'lower'): 'met' | 'not met';
/** A number as the drawing writes it: the shortest decimal that reads back as the same number, no thousands separators. */
export declare const pdcaFigure: (value: number) => string;
export declare function computePdca(containers: readonly PdcaContainerInput[], entries: readonly PdcaEntryInput[]): PdcaResult;
