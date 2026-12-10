import { type ConversionResult } from '../common.js';
export interface DrawioOptions {
    /** Which page (diagram tab) of the file to convert, counting from 1, or its name or id (default: the first). */
    readonly diagram?: number | string;
}
/** Convert one page of a draw.io file to DDN. Never throws. */
export declare function fromDrawio(source: string, options?: DrawioOptions): ConversionResult;
