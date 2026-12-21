/**
 * adr.log@1 (catalogue C087): the records, the supersession links and the checks of one architecture decision log, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option adr_log (the name of the log), records (objects with x_adr: number, status, date, context, decision, alternatives, rationale, consequences) and links
 * (sysml.trace connectors written from the NEWER record to the OLDER record it replaces). The log records what was written: it never decides, never edits a historical record and never judges a decision.
 * The only derived values are the caption counts and the link numbers. The rules are in standard/codex/ADR-RULES.md.
 */
export declare const ADR_STATUSES: readonly ["proposed", "accepted", "rejected", "deprecated", "superseded"];
/** The order of the caption. */
export declare const ADR_CAPTION_ORDER: readonly ["accepted", "proposed", "rejected", "deprecated", "superseded"];
export interface AdrRecordInput {
    readonly key: string;
    readonly title: string;
    readonly number?: unknown;
    readonly status?: unknown;
    readonly date?: unknown;
    readonly context?: unknown;
    readonly decision?: unknown;
    readonly alternatives?: unknown;
    readonly rationale?: unknown;
    readonly consequences?: unknown;
}
export interface AdrLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
}
export type AdrCode = 'DDN-ADR-LOG' | 'DDN-ADR-STATUS' | 'DDN-ADR-FIELD' | 'DDN-ADR-SUPERSEDE' | 'DDN-ADR-DUPLICATE' | 'DDN-ADR-EMPTY';
/** `incomplete` marks something only missing (the log name, a status): a warning while drafting, an error in a review. `error` marks a wrong value. An issue with no key belongs to the whole view. */
export interface AdrIssue {
    readonly code: AdrCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface AdrRecord {
    readonly key: string;
    readonly title: string;
    readonly number: string;
    readonly status: string;
    readonly date: string;
    readonly context: string;
    readonly decision: string;
    readonly alternatives: readonly string[];
    readonly rationale: string;
    readonly consequences: string; /** The number as written, else the title. */
    readonly name: string;
}
export interface AdrLink {
    readonly key: string;
    readonly from: string;
    readonly to: string; /** From 1, in the order written; a repeated link takes no number. */
    readonly number: number;
}
export interface AdrResult {
    readonly records: readonly AdrRecord[];
    readonly links: readonly AdrLink[];
    readonly issues: readonly AdrIssue[];
}
/** The alternatives: split at every semicolon, each item trimmed, empty items dropped. */
export declare const adrItems: (value: unknown) => string[];
export declare function computeAdr(inputs: readonly AdrRecordInput[], links: readonly AdrLinkInput[], log: unknown, known?: ReadonlySet<string>): AdrResult;
/** "6 records: 3 accepted, 1 proposed" ("1 record"); a count of zero is left out and a record with another or no status is in the first number only. */
export declare function adrCaption(result: AdrResult): string;
