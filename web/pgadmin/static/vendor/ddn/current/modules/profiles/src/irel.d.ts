/**
 * irel.diagram@1 (catalogue C038): the counts, the checks and the circle arithmetic of one interrelationship diagram, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: issues (objects with an optional x_irel.note) and influences (sysml.trace connectors written from the issue that
 * influences to the issue that is influenced, with an optional label and x_irel.note). The only derived values are the number of influences leaving and arriving
 * at each issue and the caption. The diagram never works out causes and never ranks, colours or marks an issue; the rules are in standard/codex/IREL-RULES.md.
 */
export interface IrelIssueInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
}
export interface IrelLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
    readonly label?: unknown;
    readonly note?: unknown;
}
export interface IrelIssue {
    readonly code: 'DDN-IREL-SELF' | 'DDN-IREL-DUPLICATE' | 'DDN-IREL-ORPHAN' | 'DDN-IREL-SMALL' | 'DDN-IREL-LARGE';
    readonly message: string;
    readonly key?: string;
}
export interface IrelNode {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The number of different influences leaving this issue. */
    readonly out: number;
    /** The number of different influences arriving at this issue. */
    readonly in: number;
    /** The position in the order written, from 0. */
    readonly index: number;
}
export interface IrelLink {
    readonly from: string;
    readonly to: string;
    readonly label: string;
    readonly note: string;
    /** The same two issues also have an influence the other way: the two arrows are drawn as arcs. */
    readonly opposite: boolean;
}
export interface IrelResult {
    /** In the order written. */
    readonly nodes: readonly IrelNode[];
    /** The different influences between two different issues, in the order written; a repeated influence counts once (the first one written is kept). */
    readonly links: readonly IrelLink[];
    readonly issues: readonly IrelIssue[];
}
/** More issues than this is the warning DDN-IREL-LARGE. */
export declare const IREL_LARGE = 12;
/** "5 issues, 7 influences" ("1 issue, 1 influence"). */
export declare const irelCaption: (issues: number, influences: number) => string;
export declare function computeIrel(inputs: readonly IrelIssueInput[], links: readonly IrelLinkInput[]): IrelResult;
/** The circle: the radius from the number of issues n and the largest box (w by h): 0 for one issue, otherwise the larger of 120 and the radius at which two neighbouring boxes are a diagonal plus 40 apart, rounded up. */
export declare const irelRadius: (n: number, w: number, h: number) => number;
/** The centre of issue i of n on a circle of radius r round (cx, cy): the first at the top, then clockwise on the screen, each coordinate rounded to two decimals. */
export declare function irelCentre(i: number, n: number, r: number, cx: number, cy: number): {
    x: number;
    y: number;
};
