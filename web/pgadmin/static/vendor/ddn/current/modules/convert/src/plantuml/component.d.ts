import { Writer, type ConversionResult, type Line, type Notes } from '../common.js';
import { type Context } from './common.js';
/** One thing declared in the diagram: a leaf element, or a group (a container that opened `{`). */
export interface Ent {
    readonly id: number;
    alias: string;
    /** The PlantUML keyword, lower case, without a trailing `/` ("component", "node", "actor", "package"...). */
    kind: string;
    label: string;
    readonly line: number;
    parent?: Ent;
    container: boolean;
    /** Created by a link, not declared. */
    implicit: boolean;
    /** `actor/` and `usecase/` (the "business" variants). */
    business: boolean;
    direction?: 'input' | 'output';
}
export type Head = 'none' | 'arrow' | 'triangle' | 'composition' | 'aggregation' | 'other';
export interface Link {
    from: Ent;
    to: Ent;
    line: number;
    /** Label text without any stereotype. */
    text: string;
    /** The first `<<stereotype>>` of the label, as written, without the angle brackets. */
    stereo: string;
    dotted: boolean;
    /** What is drawn at the `from` end and at the `to` end (after the link is turned so the arrowhead points at `to`). */
    tail: Head;
    head: Head;
    fromMult: string;
    toMult: string;
}
export interface Model {
    readonly ents: Ent[];
    readonly links: Link[];
}
/**
 * Read the lines of a use case, component or deployment diagram. `implicit` says what a name that is only used in a link
 * (never declared) becomes, from the shape it was written in ("bare", "usecase", "actor", "component", "interface", "quoted").
 */
export declare function parseDescription(lines: readonly Line[], notes: Notes, implicit: (shape: string) => string): Model;
/** The leaf elements below a group, at any depth. */
export declare function descendants(group: Ent, ents: readonly Ent[]): Ent[];
/** Would adding the edge from→to close a cycle among the edges already accepted? */
export declare class Acyclic {
    private readonly out;
    allows(from: Ent, to: Ent): boolean;
    add(from: Ent, to: Ent): void;
}
/** `x_endlabels` metadata for a link that carries end multiplicities. */
export declare function endLabels(link: Link): Record<string, unknown> | undefined;
export interface Region {
    id: string;
    name: string;
    scope?: string;
    members: string[];
}
/** The `with` block of a view: layout direction and frames. */
export declare function viewWith(out: Writer, direction: 'down' | 'right' | undefined, regions: readonly Region[]): void;
export declare function fromPlantUmlComponent(lines: Line[], context: Context): ConversionResult;
