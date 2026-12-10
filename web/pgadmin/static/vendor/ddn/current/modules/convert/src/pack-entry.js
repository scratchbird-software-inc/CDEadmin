// The converter pack: this module is bundled on its own into the optional resource ddn-convert (a classic script beside
// the tool pages, the standalone converter page and the command-line tool). It hands the converters to whoever loaded it.
import { fromMermaid, fromDot, fromPlantUml, fromStructurizr, fromBpmn, fromGraphMl, fromDrawio, PLANTUML_KINDS, PLANTUML_UNSUPPORTED, MERMAID_TYPES, MERMAID_UNSUPPORTED } from './index.js';
globalThis.DDN_REGISTER_CONVERTER?.({ fromMermaid, fromDot, fromPlantUml, fromStructurizr, fromBpmn, fromGraphMl, fromDrawio, PLANTUML_KINDS, PLANTUML_UNSUPPORTED, MERMAID_TYPES, MERMAID_UNSUPPORTED });
//# sourceMappingURL=pack-entry.js.map