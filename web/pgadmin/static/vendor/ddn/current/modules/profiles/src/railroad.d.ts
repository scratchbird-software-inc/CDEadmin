/**
 * railroad.syntax@1 (item 1.12h): the EBNF-style rule expression shared by the verifier and the renderer.
 *   alternatives := sequence ('|' sequence)*
 *   sequence     := item*                      (empty means "nothing")
 *   item         := atom ('?' | '*' | '+')?
 *   atom         := 'text' | "text" | name | '(' alternatives ')'
 * Names are letters, digits, '_' and '-', starting with a letter or '_'.
 */
export type RailNode = {
    readonly kind: 'terminal';
    readonly text: string;
} | {
    readonly kind: 'rule';
    readonly name: string;
} | {
    readonly kind: 'sequence';
    readonly items: readonly RailNode[];
} | {
    readonly kind: 'choice';
    readonly items: readonly RailNode[];
} | {
    readonly kind: 'optional' | 'zeroOrMore' | 'oneOrMore';
    readonly item: RailNode;
};
export type RailParse = {
    readonly ok: true;
    readonly node: RailNode;
} | {
    readonly ok: false;
    readonly error: string;
    readonly at: number;
};
export declare function parseRailroad(source: string): RailParse;
/** The rule names an expression refers to. */
export declare function railroadReferences(node: RailNode): string[];
