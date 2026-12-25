import type { ConversionResult, PlantUmlOptions } from '../../convert/src/index.js';
import type { StructurizrOptions } from '../../convert/src/structurizr/structurizr.js';
import type { BpmnOptions } from '../../convert/src/bpmn/bpmn.js';
import type { GraphMlOptions } from '../../convert/src/graphml/graphml.js';
import type { DrawioOptions } from '../../convert/src/drawio/drawio.js';
/** Convert Mermaid text to DDN with the converter pack. Resolves with an explanation, never an error, when the pack is missing. */
export declare const fromMermaid: (text: string) => Promise<ConversionResult>;
/** Convert Graphviz DOT text to DDN. Same pack, same result shape, same explanation when the pack is missing. */
export declare const fromDot: (text: string) => Promise<ConversionResult>;
/** Convert one PlantUML diagram to DDN; `options.diagram` picks which one, counting from 1. */
export declare const fromPlantUml: (text: string, options?: PlantUmlOptions) => Promise<ConversionResult>;
/** Convert one Structurizr DSL view to DDN; `options.view` is its number (from 1) or its key. */
export declare const fromStructurizr: (text: string, options?: StructurizrOptions) => Promise<ConversionResult>;
/** Convert one BPMN 2.0 XML process or collaboration to DDN; `options.diagram` is its number (from 1) or its id. */
export declare const fromBpmn: (text: string, options?: BpmnOptions) => Promise<ConversionResult>;
/** Convert one GraphML graph to DDN; `options.graph` is its number (from 1) or its id. */
export declare const fromGraphMl: (text: string, options?: GraphMlOptions) => Promise<ConversionResult>;
/** Convert one draw.io page to DDN; `options.diagram` is its number (from 1), name or id. */
export declare const fromDrawio: (text: string, options?: DrawioOptions) => Promise<ConversionResult>;
/** All seven converters, for the entries that put them on the `DDN` global. */
export declare const converters: {
    fromMermaid: (text: string) => Promise<ConversionResult>;
    fromDot: (text: string) => Promise<ConversionResult>;
    fromPlantUml: (text: string, options?: PlantUmlOptions) => Promise<ConversionResult>;
    fromStructurizr: (text: string, options?: StructurizrOptions) => Promise<ConversionResult>;
    fromBpmn: (text: string, options?: BpmnOptions) => Promise<ConversionResult>;
    fromGraphMl: (text: string, options?: GraphMlOptions) => Promise<ConversionResult>;
    fromDrawio: (text: string, options?: DrawioOptions) => Promise<ConversionResult>;
};
