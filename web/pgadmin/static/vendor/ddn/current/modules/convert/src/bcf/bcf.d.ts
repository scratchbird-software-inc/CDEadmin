import { type ConversionNote, type ConversionResult } from '../common.js';
/** Read a BCF package (3.0; 2.0 and 2.1 too, reported) into SBN text. `input` is the bytes of the .bcfzip file. Never throws. */
export declare function fromBcf(input: Uint8Array | ArrayBuffer): ConversionResult;
export interface BcfExportOptions {
    /** Which bim.issues@1 view of the SBN to write, counting from 1, or its id or name (default: the first). */
    readonly view?: number | string;
}
export interface BcfExportResult {
    /** The .bcfzip file; empty when nothing could be written. */
    readonly bytes: Uint8Array;
    readonly report: readonly ConversionNote[];
    readonly topics: number;
}
/** A GUID that depends only on the text given (so exporting the same SBN twice gives the same bytes); it is shaped like a version 4 UUID but is not random. */
export declare function derivedGuid(text: string): string;
/** Write one bim.issues@1 view of SBN text as a BCF 3.0 package (a .bcfzip, stored entries). Never throws. */
export declare function toBcf(sbn: string, options?: BcfExportOptions): BcfExportResult;
