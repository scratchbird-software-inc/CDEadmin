import type { ConversionResult, Line } from '../common.js';
import { type ParsedMember } from '../mermaid/class.js';
import { type Context } from './common.js';
export declare const NAME: string;
export declare const BODY: string;
export declare const relationPattern: (name: string) => RegExp;
/** One member line, taken apart; 'separator' for a compartment separator, undefined for nothing. */
export declare function parseMember(raw: string, literal: boolean): ParsedMember | 'separator' | undefined;
export declare function fromPlantUmlClass(lines: Line[], context: Context): ConversionResult;
