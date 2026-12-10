import { type ConversionResult } from '../common.js';
export interface BpmnOptions {
    /** Which process or collaboration of the file to convert, counting from 1, or its id (default: the first). */
    readonly diagram?: number | string;
}
/** Convert BPMN 2.0 XML to DDN. Never throws; what cannot be converted is in the report. */
export declare function fromBpmn(text: string, options?: BpmnOptions): ConversionResult;
