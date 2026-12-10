import { Notes, type ConversionResult, type Line } from '../common.js';
export type Shape = 'rect' | 'round' | 'stadium' | 'subroutine' | 'cylinder' | 'circle' | 'double' | 'asymmetric' | 'rhombus' | 'hexagon' | 'lean-r' | 'lean-l' | 'trapezoid' | 'trapezoid-alt' | 'document' | 'other';
export interface Node {
    id: string;
    text?: string;
    shape?: Shape;
    line: number;
    group?: string;
}
export interface Edge {
    from: string;
    to: string;
    text?: string;
    kind: string;
    line: number;
}
export interface Group {
    id: string;
    title: string;
    members: string[];
    line: number;
}
export declare function flowchart(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** The flowchart a parsed graph becomes: roles from shapes, groups as regions, everything approximated reported. Shared by the
 * Mermaid and Graphviz DOT converters. `diagram` names the source diagram type in the result. */
export declare function writeFlowchart(nodes: Map<string, Node>, edges: Edge[], groups: Group[], direction: string | undefined, title: string | undefined, notes: Notes, diagram: string): ConversionResult;
