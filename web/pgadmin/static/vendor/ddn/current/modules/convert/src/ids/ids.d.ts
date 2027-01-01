import { type ConversionResult } from '../common.js';
import { type TextExport } from '../sbn-read.js';
/** Convert an IDS 1.0 file to SBN (bim.requirements@1). Never throws. */
export declare function fromIds(source: string): ConversionResult;
/** Export the first bim.requirements@1 view of SBN text as an IDS 1.0 file. Never throws. */
export declare function toIds(sbn: string): TextExport;
