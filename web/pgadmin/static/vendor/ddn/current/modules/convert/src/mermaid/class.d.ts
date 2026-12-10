import { Notes, type ConversionResult, type Line } from '../common.js';
/** A member the caller already took apart (PlantUML); Mermaid members are raw text the writer takes apart itself. */
export interface ParsedMember {
    name: string;
    type?: string;
    kind: 'attribute' | 'operation' | 'literal';
    visibility?: string;
    static?: boolean;
    abstract?: boolean;
}
export interface Member {
    text: string;
    line: number;
    parsed?: ParsedMember;
}
export interface Klass {
    id: string;
    title?: string;
    stereotype?: string;
    members: Member[];
    line: number;
    role?: string;
    templates?: string[];
    pkg?: string;
    notes?: string[];
}
export interface Relation {
    from: string;
    to: string;
    kind: string;
    fromMult?: string;
    toMult?: string;
    text?: string;
    line: number;
    role?: string;
    associationClass?: string;
    notes?: string[];
}
export interface Package {
    id: string;
    title?: string;
    parent?: string;
    line: number;
}
/** What the writer needs; `exact` turns on the reports and marks a converter with richer input wants (Mermaid leaves it off). */
export interface ClassModel {
    classes: Map<string, Klass>;
    relations: Relation[];
    comments: string[];
    packages?: Map<string, Package>;
    direction?: 'down' | 'right';
    exact?: boolean;
}
export declare function classDiagram(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** Write the DDN for a class model (shared by the Mermaid and PlantUML converters). */
export declare function writeClassDiagram(model: ClassModel, title: string | undefined, notes: Notes): ConversionResult;
