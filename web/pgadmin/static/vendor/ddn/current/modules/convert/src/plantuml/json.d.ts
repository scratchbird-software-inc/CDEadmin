import { type ConversionResult, type Line, type Notes } from '../common.js';
import type { Context } from './common.js';
export declare const DATA_PROFILE = "sbn@1";
/** Parsed data: scalars, arrays and objects (a Map keeps key order and allows duplicate-free numeric-looking keys). */
export type Data = string | number | boolean | null | Data[] | Map<string, Data>;
/** JSON text to Data. Throws SyntaxError on invalid JSON. */
export declare function parseJson(text: string): Data;
export declare const isContainerData: (v: Data) => v is Data[] | Map<string, Data>;
/** Write Data as an SBN element tree. `line` is the source line used for reports. */
export declare function writeData(value: Data, title: string, diagram: string, line: number, notes: Notes, viewTitle: string | undefined): ConversionResult;
/** `#highlight "a" / "b"` lines: reported, then removed from the text. */
export declare function stripHighlights(lines: Line[], notes: Notes): Line[];
export declare function fromPlantUmlJson(lines: Line[], context: Context): ConversionResult;
