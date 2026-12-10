import type { ConversionResult, Line } from '../common.js';
import { type Attribute } from '../mermaid/er.js';
import { type Context } from './common.js';
/** One attribute line of an entity body; undefined for a separator. */
export declare function parseAttribute(raw: string): (Attribute & {
    extraKeys: string[];
    mandatory: boolean;
}) | 'separator' | undefined;
export declare function fromPlantUmlEr(lines: Line[], context: Context): ConversionResult;
