import { type ConversionResult } from '../common.js';
export { PLANTUML_KINDS, PLANTUML_UNSUPPORTED } from './common.js';
export interface PlantUmlOptions {
    readonly diagram?: number;
}
/** Convert one PlantUML diagram to DDN. Unsupported kinds return empty DDN with an explanation. */
export declare function fromPlantUml(text: string, options?: PlantUmlOptions): ConversionResult;
