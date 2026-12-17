/**
 * eightd.report@1 (catalogue C061): the placing, the checks and the figures of one Eight Disciplines (8D) report, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: eight disciplines (a container each, with x_eightd.discipline and a status), the entries written inside them
 * (objects, each with an optional x_eightd.note, kind and owner, and on a cause entry a verified mark). The only derived values are the number of disciplines
 * done and the number of causes verified. The rules are in standard/codex/EIGHTD-RULES.md. It records an investigation; it proves nothing about a fix.
 */
export type EightdDiscipline = 'd1' | 'd2' | 'd3' | 'd4' | 'd5' | 'd6' | 'd7' | 'd8';
/** The eight disciplines, in the order of the report. */
export declare const EIGHTD_DISCIPLINES: readonly EightdDiscipline[];
export type EightdKind = 'member' | 'fact' | 'containment' | 'cause' | 'action' | 'validation' | 'prevention';
export declare const EIGHTD_KINDS: readonly EightdKind[];
export type EightdStatus = 'open' | 'active' | 'done';
export interface EightdContainerInput {
    readonly key: string;
    readonly title: string;
    readonly discipline?: unknown;
    readonly status?: unknown;
    readonly members: readonly string[];
}
export interface EightdEntryInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
    readonly kind?: unknown;
    readonly owner?: unknown;
    readonly verified?: unknown;
}
/** `incomplete` marks something that is only missing (a discipline name): a warning while the file is a draft, an error in a review. */
export interface EightdIssue {
    readonly code: 'DDN-8D-DISCIPLINE' | 'DDN-8D-EMPTY' | 'DDN-8D-ORDER' | 'DDN-8D-CAUSE' | 'DDN-8D-VALIDATION' | 'DDN-8D-MEMBER';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface EightdEntry {
    readonly key: string;
    readonly title: string;
    /** The note as written (trimmed), or '' when none. */
    readonly note: string;
    /** The owner as written (trimmed), or '' when none. */
    readonly owner: string;
    /** The kind, or '' when none (or not one of the seven). */
    readonly kind: EightdKind | '';
    /** Cause entries only: true when verified is yes. */
    readonly verified: boolean;
}
export interface EightdDisciplineResult {
    readonly discipline: EightdDiscipline;
    /** The entries in the order written (the entries of every container that names this discipline, in the order those containers are written). */
    readonly entries: readonly EightdEntry[];
    /** The status of the first container of the discipline; open when none. */
    readonly status: EightdStatus;
}
export interface EightdResult {
    /** Always eight, in the order of the report. */
    readonly disciplines: readonly EightdDisciplineResult[];
    /** Entries that are in no discipline, in the order written: they are listed under the picture. */
    readonly unplaced: readonly EightdEntry[];
    /** How many disciplines are done. */
    readonly done: number;
    /** D4: the entries of kind cause, and how many of them are marked verified yes. */
    readonly causes: number;
    readonly verifiedCauses: number;
    readonly issues: readonly EightdIssue[];
}
/** The plain name of a discipline, as drawn. */
export declare function eightdName(discipline: EightdDiscipline): string;
/** The one-line plain description under the name, as drawn. */
export declare function eightdDescription(discipline: EightdDiscipline): string;
/** "3 of 8 disciplines done". */
export declare const eightdDoneText: (done: number) => string;
/** "1 of 3 causes verified". */
export declare const eightdCauseText: (verified: number, causes: number) => string;
export declare function computeEightd(containers: readonly EightdContainerInput[], entries: readonly EightdEntryInput[]): EightdResult;
