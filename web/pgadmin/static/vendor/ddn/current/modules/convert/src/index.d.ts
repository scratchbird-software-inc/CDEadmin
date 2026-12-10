import { type ConversionResult } from './common.js';
export { fromDot } from './dot/dot.js';
export { fromPlantUml, PLANTUML_KINDS, PLANTUML_UNSUPPORTED, type PlantUmlOptions } from './plantuml/index.js';
export type { ConversionNote, ConversionResult } from './common.js';
/** The Mermaid diagram types this converter reads, by their header word. */
export declare const MERMAID_TYPES: readonly ["flowchart", "graph", "sequenceDiagram", "classDiagram", "stateDiagram", "stateDiagram-v2", "erDiagram", "pie", "xychart-beta", "xychart", "sankey-beta", "sankey", "quadrantChart", "radar-beta", "treemap-beta", "mindmap", "timeline", "journey", "gantt", "gitGraph", "block-beta", "block", "packet-beta", "packet", "requirementDiagram", "C4Context", "C4Container", "C4Component", "C4Dynamic", "C4Deployment"];
/** Mermaid diagram types that have no DDN counterpart yet; they are reported, never guessed. */
export declare const MERMAID_UNSUPPORTED: readonly ["architecture-beta", "kanban", "zenuml", "info", "ishikawa", "venn", "treeView", "wardley-beta", "eventmodeling"];
/** Convert one Mermaid diagram to DDN. Unsupported diagram types return empty DDN with an explanation. */
export declare function fromMermaid(text: string): ConversionResult;
export { fromStructurizr, type StructurizrOptions } from './structurizr/structurizr.js';
export { fromBpmn, type BpmnOptions } from './bpmn/bpmn.js';
export { fromGraphMl, type GraphMlOptions } from './graphml/graphml.js';
export { fromDrawio, type DrawioOptions } from './drawio/drawio.js';
