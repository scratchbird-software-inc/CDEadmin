/**
 * doc.explain@1 (catalogue C126): the question, the concepts, the rationales, the alternatives, the evidence and the links of one explanation, and the checks, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: elements with the role object and x_explain.kind question, concept, rationale, alternative or evidence, and links (assoc, x_explain.kind supports) from an evidence item to the rationale
 * or alternative it supports. The only derived values are counts of what is written: the links of each claim, the claims of each evidence item, the claims with no evidence linked and the evidence linked to no claim.
 * Nothing is run, proved, graded, published or certified: the picture states what is linked, not whether it is true. The rules are in standard/codex/DOC-EXPLAIN-RULES.md.
 */
export declare const EXPLAIN_SECTION_KINDS: readonly ["concept", "rationale", "alternative"];
export declare const EXPLAIN_MAX_SECTIONS = 30;
export declare const EXPLAIN_MAX_EVIDENCE = 20;
export interface ExplainObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly text?: unknown;
    readonly id?: unknown;
    readonly source?: unknown;
    readonly diagram?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface ExplainLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly title?: unknown;
    readonly kind?: unknown;
    readonly note?: unknown;
}
export type ExplainCode = 'SBN-EXPLAIN-KIND' | 'SBN-EXPLAIN-QUESTION' | 'SBN-EXPLAIN-SECTION' | 'SBN-EXPLAIN-EVIDENCE' | 'SBN-EXPLAIN-LINK' | 'SBN-EXPLAIN-LIMIT' | 'SBN-EXPLAIN-OUTSIDE' | 'SBN-EXPLAIN-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface ExplainIssue {
    readonly code: ExplainCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface ExplainQuestion {
    readonly key: string;
    readonly title: string;
    readonly text: string;
}
/** A concept, rationale or alternative as drawn. `links` are the indexes (in `evidence`) of the evidence items linked to it, in the order the links are written; only a rationale or an alternative has any. */
export interface ExplainSection {
    readonly key: string;
    readonly kind: typeof EXPLAIN_SECTION_KINDS[number];
    readonly title: string;
    readonly text: string;
    readonly note: string;
    readonly claim: boolean;
    readonly links: readonly number[];
}
/** An evidence item as drawn: every field as written (a missing one is ''); `claims` is the number of claims it is linked to. */
export interface ExplainEvidence {
    readonly key: string;
    readonly id: string;
    readonly statement: string;
    readonly source: string;
    readonly diagram: string;
    readonly note: string;
    readonly claims: number;
}
export interface ExplainResult {
    readonly question: ExplainQuestion | undefined;
    readonly sections: readonly ExplainSection[];
    readonly evidence: readonly ExplainEvidence[];
    readonly links: number;
    /** The titles of the claims with no evidence linked, and the ids (or '?') of the evidence items linked to no claim, each in the order written. */
    readonly unsupported: readonly string[];
    readonly unlinked: readonly number[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly ExplainIssue[];
}
/** "6 sections, 4 evidence items, 5 links" ("1 section", "1 evidence item", "1 link"). */
export declare const explainCaption: (s: number, e: number, l: number) => string;
/** The words of the kinds, as drawn. */
export declare const explainKindLabel: (kind: string) => string;
export declare function computeExplain(objectsIn: readonly ExplainObjectInput[], linksIn: readonly ExplainLinkInput[]): ExplainResult;
