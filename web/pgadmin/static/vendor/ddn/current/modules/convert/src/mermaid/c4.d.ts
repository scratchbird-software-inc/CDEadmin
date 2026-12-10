import { Notes, type ConversionResult, type Line } from '../common.js';
export type Mode = 'context' | 'container' | 'component' | 'dynamic' | 'deployment';
export declare const PROFILES: Record<Mode, string>;
export type Kind = 'person' | 'system' | 'container' | 'component' | 'node';
export type Shape = '' | 'db' | 'queue';
export interface Node {
    alias: string;
    kind: Kind;
    shape: Shape;
    external: boolean;
    label: string;
    techn?: string;
    descr?: string;
    parent?: Boundary;
    line: number;
}
export interface Boundary {
    alias: string;
    label: string;
    role: 'enterprise' | 'system' | 'container' | 'boundary' | 'node';
    techn?: string;
    descr?: string;
    parent?: Boundary;
    line: number;
}
export interface Rel {
    from: string;
    to: string;
    label?: string;
    techn?: string;
    index?: string;
    line: number;
}
export declare function c4(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** Write the DDN for a C4 model (elements, boundaries, relationships); shared with the PlantUML converter. */
export declare function writeC4(mode: Mode, profile: string, header: string, heading: string | undefined, nodes: Map<string, Node>, boundaries: Map<string, Boundary>, rels: Rel[], notes: Notes): ConversionResult;
