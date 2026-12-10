import type { ConversionResult, Line } from '../common.js';
import type { Context } from './common.js';
import { type Data } from './json.js';
/** YAML text (one document) to Data. Throws YamlError. */
export declare function parseYaml(lines: Line[]): Data;
export declare function fromPlantUmlYaml(lines: Line[], context: Context): ConversionResult;
