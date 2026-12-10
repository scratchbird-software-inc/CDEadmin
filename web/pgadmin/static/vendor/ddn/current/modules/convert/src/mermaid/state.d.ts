import { Notes, type ConversionResult, type Line } from '../common.js';
export type StateKind = 'state' | 'initial' | 'final' | 'choice' | 'forkjoin' | 'history' | 'deephistory' | 'entrypoint' | 'exitpoint';
/** A state (or pseudostate) of a parsed state machine. The fields after `line` are used by the PlantUML converter only. */
export interface State {
    id: string;
    title?: string;
    kind: StateKind;
    parent?: string;
    line: number;
    /** Display name for a pseudostate (history, choice, …) whose id is not something to show. */
    label?: string;
    /** Which concurrent region of its parent composite state the state is in (0 when the parent has just one). */
    section?: number;
    entry?: string;
    exit?: string;
    doing?: string;
    internal?: string[];
    description?: string;
}
export interface Transition {
    from: string;
    to: string;
    text?: string;
    line: number;
    event?: string;
    guard?: string;
    effect?: string;
}
export interface StateWrite {
    /** The DDN profile; by default state.composite@1 when states nest, else state.flat@1. */
    profile?: string;
    /** The source diagram type named in the result. */
    diagram?: string;
    /** A layout direction already in DDN words (down, up, left, right). */
    layout?: string;
    /** Regions nest (each holds only its own states and names its parent) instead of holding every descendant. */
    tree?: boolean;
}
export declare function stateDiagram(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** The state machine a parsed diagram becomes: states and pseudostates as elements, composite states as regions, transitions
 * with their event, guard and effect. Shared by the Mermaid and PlantUML converters. */
export declare function writeState(states: Map<string, State>, transitions: Transition[], comments: string[], layout: string | undefined, title: string | undefined, notes: Notes, options?: StateWrite): ConversionResult;
