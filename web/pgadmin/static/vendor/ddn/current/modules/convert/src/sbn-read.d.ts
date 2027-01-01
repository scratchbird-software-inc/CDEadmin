import type { ConversionNote } from './common.js';
/** The result of an export: the file's text, and what the file could not hold or had to be filled in for. */
export interface TextExport {
    /** The file's text. Empty when nothing could be exported. */
    readonly text: string;
    /** The target format, for example "ids" or "xes". */
    readonly format: string;
    /** The SBN diagram type the export read, for example "bim.requirements@1". */
    readonly profile?: string;
    /** `line` is the line of the SBN text the note is about (0 when it is about the whole file). */
    readonly report: readonly ConversionNote[];
}
export interface SbnItem {
    /** The name written after `element`. */
    readonly name: string;
    /** `with id`, else the name. */
    readonly id: string;
    /** The title after ` : `, else `with title`. */
    readonly title?: string;
    /** The word after `as` (quotes removed); `container` when elements are nested in it, else `object`, when none is written. */
    readonly role: string;
    /** Everything under the element's `with` (dotted keys become nested objects). */
    readonly props: Record<string, unknown>;
    /** `props.metadata` when it is an object. */
    readonly meta: Readonly<Record<string, unknown>>;
    /** Elements written nested in this one. */
    readonly children: SbnItem[];
    /** The ids of the nested elements, then the ids listed in `with members`. */
    readonly members: readonly string[];
    readonly line: number;
}
export interface SbnViewRead {
    readonly profile: string;
    readonly name: string;
    readonly title?: string;
    /** The elements written directly in the view, in the order written (an element inside a container is in `children`). */
    readonly items: SbnItem[];
    /** Connectors and the like in the view. */
    readonly relations: number;
}
/** What `readSbn` returns for the exporters that need every view and the long form. */
export interface SbnElement {
    readonly id: string;
    readonly name: string;
    readonly role: string;
    readonly title: string;
    readonly line: number;
    readonly props: Record<string, unknown>;
    readonly members: readonly string[];
}
export interface SbnView {
    readonly id: string;
    readonly name: string;
    readonly profile: string;
    readonly title: string;
    readonly line: number;
    readonly props: Record<string, unknown>;
    readonly elements: readonly SbnElement[];
}
export interface SbnRead {
    readonly views: readonly SbnView[];
    readonly problems: readonly {
        line: number;
        message: string;
    }[];
}
/**
 * Read the first view of one of the given diagram types from SBN text. Problems with the text, and any other views, are written to
 * `notes`; undefined when the text has no such view.
 */
export declare function readSbnView(text: string, profiles: readonly string[], notes: {
    problem(line: number, message: string): void;
}): SbnViewRead | undefined;
/** Every view of the SBN text, with the elements of each (a long-form view lists them in `selection.include`), for the exporters that choose among views. */
export declare function readSbn(text: string): SbnRead;
/** A metadata value (in the bag of the diagram type) as text: strings as written, numbers and words as written; undefined when not written. */
export declare function field(item: SbnItem, bagName: string, key: string): string | undefined;
