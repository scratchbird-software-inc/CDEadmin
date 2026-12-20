/**
 * qfd.house@1 (catalogue C067): the cells, the roof, the importance and the checks of one house of quality, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: needs (objects with x_qfd weight, note and links "Title:number, Title:number"), characteristics (objects with x_qfd unit, direction, note),
 * the roof (assoc connectors between two characteristics with x_qfd.correlation) and the view option qfd_strengths (a legend, never read). It records what was written: it never decides
 * which trade-off is valid, proposes a target, ranks a characteristic or normalises a weight. The only derived value is the importance of each characteristic. Rules: standard/codex/QFD-RULES.md.
 */
export interface QfdItemInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly weight?: unknown;
    readonly unit?: unknown;
    readonly direction?: unknown;
    readonly note?: unknown;
    readonly links?: unknown;
}
export interface QfdLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly correlation?: unknown;
}
/** `incomplete` marks something only missing (a weight, a kind, a legend, a correlation word): a warning while the file is a draft, an error in a review. `error` marks a wrong value. */
export interface QfdIssue {
    readonly code: 'DDN-QFD-WEIGHT' | 'DDN-QFD-LINKS' | 'DDN-QFD-KIND' | 'DDN-QFD-DIRECTION' | 'DDN-QFD-CORRELATION' | 'DDN-QFD-DUPLICATE' | 'DDN-QFD-EMPTY' | 'DDN-QFD-STRENGTHS';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface QfdNeed {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The weight; undefined when missing or not a finite number that is not negative (the need adds nothing). */
    readonly weight: number | undefined;
    /** The weight as written when it is present but not valid; '' otherwise. */
    readonly written: string;
    /** The number written for each characteristic (in the order of the columns); undefined when none. */
    readonly cells: readonly (number | undefined)[];
    /** Parts of the links text that did not read, that name no characteristic, or that repeat one, as written. */
    readonly notRead: readonly string[];
    readonly offHouse: readonly string[];
    readonly repeated: readonly string[];
}
export interface QfdChar {
    readonly key: string;
    readonly title: string;
    readonly unit: string;
    readonly note: string;
    readonly direction: '' | 'up' | 'down' | 'target';
    readonly badDirection: string;
    readonly importance: number;
}
/** A drawn roof mark: the columns i before j (from 0), and the sign. */
export interface QfdRoof {
    readonly key: string;
    readonly i: number;
    readonly j: number;
    readonly sign: '+' | '-';
}
/** A correlation that is not drawn: the titles of its ends as written, the word as written and the reason. */
export interface QfdSkipped {
    readonly key: string;
    readonly a: string;
    readonly b: string;
    readonly word: string;
    readonly why: string;
}
export interface QfdResult {
    readonly needs: readonly QfdNeed[];
    readonly chars: readonly QfdChar[];
    readonly roof: readonly QfdRoof[];
    readonly skipped: readonly QfdSkipped[];
    readonly unplaced: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly issues: readonly QfdIssue[];
}
/** A displayed number: at most 4 decimals, trailing zeros removed, never "-0". */
export declare const qfdNumber: (v: number) => string;
export declare const qfdCaption: (n: number, c: number) => string;
/** The ring style of a strength: 1 an open circle, 3 a double ring, 9 a filled circle; any other number has none. */
export declare const qfdBand: (v: number) => 1 | 3 | 9 | 0;
export declare function computeQfd(items: readonly QfdItemInput[], links: readonly QfdLinkInput[], strengths?: unknown): QfdResult;
