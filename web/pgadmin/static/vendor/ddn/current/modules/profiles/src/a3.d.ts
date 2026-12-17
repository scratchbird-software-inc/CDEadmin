export type A3Section = 'background' | 'current' | 'target' | 'analysis' | 'countermeasures' | 'plan' | 'followup';
/** The seven sections, in the order of the sheet: the first four in the left column, the last three in the right. */
export declare const A3_SECTIONS: readonly A3Section[];
export type A3Kind = 'fact' | 'measure' | 'action' | 'evidence';
export declare const A3_KINDS: readonly A3Kind[];
export interface A3ContainerInput {
    readonly key: string;
    readonly title: string;
    readonly section?: unknown;
    readonly members: readonly string[];
}
export interface A3EntryInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
    readonly kind?: unknown;
    readonly owner?: unknown;
    readonly due?: unknown;
    readonly baseline?: unknown;
    readonly target?: unknown;
    readonly unit?: unknown;
}
/** `incomplete` marks something that is only missing (a section name or a placing): a warning while the file is a draft, an error in a review. */
export interface A3Issue {
    readonly code: 'DDN-A3-SECTION' | 'DDN-A3-EMPTY' | 'DDN-A3-TARGET' | 'DDN-A3-ANALYSIS' | 'DDN-A3-OWNER' | 'DDN-A3-DATE' | 'DDN-A3-NUMBER';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface A3Entry {
    readonly key: string;
    readonly title: string;
    /** The note as written (trimmed), or '' when none. */
    readonly note: string;
    /** The owner as written (trimmed), or '' when none. */
    readonly owner: string;
    /** The kind, or '' when none (or not one of the four). */
    readonly kind: A3Kind | '';
    /** Action entries only: the due date as written (trimmed), '' when none. */
    readonly due: string;
    /** Measure entries only: the numbers as written, when they are numbers, and the unit (trimmed), '' when none. */
    readonly baseline?: number;
    readonly target?: number;
    readonly unit: string;
}
export interface A3SectionResult {
    readonly section: A3Section;
    /** The entries in the order written (the entries of every container that names this section, in the order those containers are written). */
    readonly entries: readonly A3Entry[];
    /** True when a container names this section. */
    readonly claimed: boolean;
    /** The entries of kind action, and how many of them have an owner. */
    readonly actions: number;
    readonly owned: number;
}
export interface A3Result {
    /** Always seven, in the order of the sheet. */
    readonly sections: readonly A3SectionResult[];
    /** Entries that are in no section, in the order written: they are listed under the sheet. */
    readonly unplaced: readonly A3Entry[];
    readonly issues: readonly A3Issue[];
}
/** A number as written by the author: a finite number (a text such as "12" is not one). */
export declare const a3Number: (value: unknown) => number | undefined;
/** The plain name of a section, as drawn. */
export declare function a3Name(section: A3Section): string;
/** The one-line plain description under the name, as drawn. */
export declare function a3Description(section: A3Section): string;
/** "2 of 3 actions have an owner". */
export declare const a3OwnerText: (owned: number, actions: number) => string;
/** The text of a measure entry: "12.5 -> 8 min", "Baseline 12.5 min" or "Target 8 min", with the unit after the numbers; '' when it has no number. */
export declare function a3MeasureText(entry: Pick<A3Entry, 'baseline' | 'target' | 'unit'>): string;
/** Only these two sections count their actions in a line of their own. */
export declare const a3CountsActions: (section: A3Section) => boolean;
export declare function computeA3(containers: readonly A3ContainerInput[], entries: readonly A3EntryInput[]): A3Result;
