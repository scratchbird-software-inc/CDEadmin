import { type ConversionResult } from '../common.js';
export { PLANTUML_KINDS, PLANTUML_UNSUPPORTED } from './common.js';
export interface PlantUmlOptions {
    readonly diagram?: number;
}
/** Convert one PlantUML diagram to SBN. Unsupported kinds return empty SBN with an explanation. */
export declare function fromPlantUml(text: string, options?: PlantUmlOptions): ConversionResult;
