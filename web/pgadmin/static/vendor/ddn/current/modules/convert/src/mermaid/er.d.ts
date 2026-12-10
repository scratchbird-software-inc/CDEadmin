import { Notes, type ConversionResult, type Line } from '../common.js';
export interface Attribute {
    type: string;
    name: string;
    key?: string;
    comment?: string;
}
export interface Entity {
    id: string;
    title?: string;
    attributes: Attribute[];
    line: number;
    notes?: string[];
}
export interface Relationship {
    from: string;
    to: string;
    fromMark: string;
    toMark: string;
    identifying: boolean;
    text?: string;
    line: number;
}
export declare function erDiagram(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** Write the DDN for an entity model (shared by the Mermaid and PlantUML converters). */
export declare function writeEr(entities: Map<string, Entity>, relationships: Relationship[], title: string | undefined, notes: Notes, diagram?: string, direction?: 'down' | 'right'): ConversionResult;
