import { Notes, type Line } from '../common.js';
/** What a converter for one PlantUML diagram kind receives besides its lines. */
export interface Context {
    readonly notes: Notes;
    /** The kind detected (or named by the @start tag): "sequence", "class", "mindmap", … */
    readonly kind: string;
    /** `title …` (single line or block), already unquoted. */
    readonly title?: string;
    /** `left to right direction` / `top to bottom direction`, as an SBN layout direction. */
    readonly direction?: 'down' | 'right';
    readonly header?: string;
    readonly footer?: string;
    /** The C4-PlantUML library files the diagram includes (`C4_Context`, `C4_Container`, …), which name its level. */
    readonly includes?: readonly string[];
    /** 1-based number of the diagram in the file, and how many there are. */
    readonly index: number;
    readonly count: number;
}
/** One `@startXXX … @endXXX` block, as raw numbered lines (including the start and end lines). */
export interface Block {
    readonly start: string;
    readonly name?: string;
    readonly lines: Line[];
    readonly line: number;
}
/** Cut a PlantUML file into its diagrams. Text with no @start line is one `@startuml` diagram, as PlantUML's own tools accept. */
export declare function splitBlocks(text: string): Block[];
/** Text with PlantUML's creole line breaks and markup turned into plain text for an SBN label. */
export declare const plain: (value: string) => string;
export interface Prepared {
    readonly includes?: readonly string[];
    readonly lines: Line[];
    readonly title?: string;
    readonly direction?: 'down' | 'right';
    readonly header?: string;
    readonly footer?: string;
}
/**
 * Clean one diagram's lines. Removes the @start/@end lines, `'` comments and `/' … '/` blocks, joins `\` continuations, and
 * reports (as dropped) everything a diagram kind cannot use: skinparam, !theme, hide/show, scale, legends, includes. Simple
 * `!define NAME value` macros are expanded; `!include`, `!if`, functions and procedures are reported, not run.
 */
export declare function prepare(block: Block, notes: Notes): Prepared;
/** The diagram kinds this converter reads. A converter file exists for each. */
export declare const PLANTUML_KINDS: readonly ["sequence", "class", "object", "activity", "state", "usecase", "component", "deployment", "timing", "er", "c4", "chen", "mindmap", "wbs", "gantt", "json", "yaml", "network", "salt", "ebnf"];
export type Kind = typeof PLANTUML_KINDS[number];
/** PlantUML diagram types that have no SBN counterpart; reported, never guessed. */
export declare const PLANTUML_UNSUPPORTED: readonly ["archimate", "ditaa", "dot", "jcckit", "latex", "math", "regex", "files", "wire", "chronology", "board", "git", "hcl", "creole", "def", "flow", "cmapx", "bpm", "packet", "pie", "quadrant", "kanban"];
/** Which kind a diagram is: the @start tag names most; @startuml diagrams are told apart by their content. */
export declare function detectKind(block: Block, lines: readonly Line[]): Kind | undefined;
