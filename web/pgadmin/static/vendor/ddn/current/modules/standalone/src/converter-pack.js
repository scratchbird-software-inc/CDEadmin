// One thin forwarder per notation: the pack is fetched on the first call, and every converter answers in the same shape.
async function convert(name, text, options) {
    const pack = await globalThis.DDN_LOAD_CONVERTER?.().catch(() => undefined);
    if (!pack)
        return { ddn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: 'The converter pack (ddn-convert.js) was not found beside this page, so nothing was converted.' }] };
    return pack[name](text, options);
}
/** Convert Mermaid text to DDN with the converter pack. Resolves with an explanation, never an error, when the pack is missing. */
export const fromMermaid = (text) => convert('fromMermaid', text);
/** Convert Graphviz DOT text to DDN. Same pack, same result shape, same explanation when the pack is missing. */
export const fromDot = (text) => convert('fromDot', text);
/** Convert one PlantUML diagram to DDN; `options.diagram` picks which one, counting from 1. */
export const fromPlantUml = (text, options) => convert('fromPlantUml', text, options);
/** Convert one Structurizr DSL view to DDN; `options.view` is its number (from 1) or its key. */
export const fromStructurizr = (text, options) => convert('fromStructurizr', text, options);
/** Convert one BPMN 2.0 XML process or collaboration to DDN; `options.diagram` is its number (from 1) or its id. */
export const fromBpmn = (text, options) => convert('fromBpmn', text, options);
/** Convert one GraphML graph to DDN; `options.graph` is its number (from 1) or its id. */
export const fromGraphMl = (text, options) => convert('fromGraphMl', text, options);
/** Convert one draw.io page to DDN; `options.diagram` is its number (from 1), name or id. */
export const fromDrawio = (text, options) => convert('fromDrawio', text, options);
/** All seven converters, for the entries that put them on the `DDN` global. */
export const converters = { fromMermaid, fromDot, fromPlantUml, fromStructurizr, fromBpmn, fromGraphMl, fromDrawio };
//# sourceMappingURL=converter-pack.js.map