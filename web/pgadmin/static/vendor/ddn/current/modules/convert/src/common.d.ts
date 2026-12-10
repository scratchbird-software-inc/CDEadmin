/** One thing the converter approximated or left out, with the source line it came from (1-based). */
export interface ConversionNote {
    readonly line: number;
    readonly kind: 'approximated' | 'dropped' | 'unsupported';
    readonly message: string;
}
export interface ConversionResult {
    /** DDN text, ready to open. Empty when the input could not be converted at all. */
    readonly ddn: string;
    /** The source diagram type, for example "flowchart" or "erDiagram". */
    readonly diagram: string;
    /** The DDN diagram type (profile) chosen. */
    readonly profile?: string;
    readonly report: readonly ConversionNote[];
}
export declare class Notes {
    readonly list: ConversionNote[];
    approximated(line: number, message: string): void;
    dropped(line: number, message: string): void;
    unsupported(line: number, message: string): void;
}
/** A source line with its 1-based number. */
export interface Line {
    readonly n: number;
    readonly text: string;
}
/** Quote a value for DDN: always quoted, with the delimiter doubled. */
export declare const q: (value: string) => string;
/** Give every source name one file-unique DDN name; names are always written quoted. */
export declare class Names {
    private readonly used;
    private readonly map;
    name(source: string): string;
    has(source: string): boolean;
    /** A fresh name that no source name maps to. */
    fresh(base: string): string;
}
/** Indented DDN text. */
export declare class Writer {
    private readonly lines;
    line(depth: number, text: string): this;
    blank(): this;
    /** A nested property block written from a plain object; arrays become `item` lists. */
    block(depth: number, value: Record<string, unknown>): this;
    comment(depth: number, text: string): this;
    toString(): string;
}
/**
 * Split Mermaid source into lines, removing `%%` comments, the `---` front matter and `%%{init}%%` directives.
 * Returns the title from front matter when one is given.
 */
export declare function prepare(text: string, notes: Notes): {
    lines: Line[];
    title?: string;
};
export declare const unquote: (value: string) => string;
/** Mermaid label text: strip quotes, markdown backticks, and turn <br> into a space. */
export declare const label: (value: string) => string;
