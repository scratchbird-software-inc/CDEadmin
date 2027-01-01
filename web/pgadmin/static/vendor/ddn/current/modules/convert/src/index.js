// Converters into SBN. Each reads another notation and writes SBN text plus a report of what was approximated
// or left out. Meaning is carried; positions are not, because SBN does its own layout.
import { Notes, prepare } from './common.js';
import { flowchart } from './mermaid/flowchart.js';
import { sequence } from './mermaid/sequence.js';
import { classDiagram } from './mermaid/class.js';
import { stateDiagram } from './mermaid/state.js';
import { erDiagram } from './mermaid/er.js';
import { pie } from './mermaid/pie.js';
import { xychart } from './mermaid/xychart.js';
import { sankey } from './mermaid/sankey.js';
import { quadrant } from './mermaid/quadrant.js';
import { radar } from './mermaid/radar.js';
import { treemap } from './mermaid/treemap.js';
import { mindmap } from './mermaid/mindmap.js';
import { timeline } from './mermaid/timeline.js';
import { journey } from './mermaid/journey.js';
import { gantt } from './mermaid/gantt.js';
import { gitGraph } from './mermaid/gitgraph.js';
import { block } from './mermaid/block.js';
import { packet } from './mermaid/packet.js';
import { requirement } from './mermaid/requirement.js';
import { c4 } from './mermaid/c4.js';
export { fromDot } from './dot/dot.js';
export { fromPlantUml, PLANTUML_KINDS, PLANTUML_UNSUPPORTED } from './plantuml/index.js';
/** The Mermaid diagram types this converter reads, by their header word. */
export const MERMAID_TYPES = ['flowchart', 'graph', 'sequenceDiagram', 'classDiagram', 'stateDiagram', 'stateDiagram-v2', 'erDiagram',
    'pie', 'xychart-beta', 'xychart', 'sankey-beta', 'sankey', 'quadrantChart', 'radar-beta', 'treemap-beta', 'mindmap', 'timeline', 'journey', 'gantt', 'gitGraph',
    'block-beta', 'block', 'packet-beta', 'packet', 'requirementDiagram', 'C4Context', 'C4Container', 'C4Component', 'C4Dynamic', 'C4Deployment'];
/** Mermaid diagram types that have no SBN counterpart yet; they are reported, never guessed. */
export const MERMAID_UNSUPPORTED = ['architecture-beta', 'kanban', 'zenuml', 'info', 'ishikawa', 'venn', 'treeView', 'wardley-beta', 'eventmodeling'];
/** Convert one Mermaid diagram to SBN. Unsupported diagram types return empty SBN with an explanation. */
export function fromMermaid(text) {
    const notes = new Notes();
    const { lines, title } = prepare(String(text ?? ''), notes);
    const header = lines[0];
    if (!header)
        return { sbn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: 'No Mermaid diagram found' }] };
    const word = /^\s*([\w-]+)/.exec(header.text)?.[1] ?? '';
    switch (word) {
        case 'flowchart':
        case 'graph': return flowchart(lines, title, notes);
        case 'sequenceDiagram': return sequence(lines, title, notes);
        case 'classDiagram':
        case 'classDiagram-v2': return classDiagram(lines, title, notes);
        case 'stateDiagram':
        case 'stateDiagram-v2': return stateDiagram(lines, title, notes);
        case 'erDiagram': return erDiagram(lines, title, notes);
        case 'pie': return pie(lines, title, notes);
        case 'xychart-beta':
        case 'xychart': return xychart(lines, title, notes);
        case 'sankey-beta':
        case 'sankey': return sankey(lines, title, notes);
        case 'quadrantChart': return quadrant(lines, title, notes);
        case 'radar-beta': return radar(lines, title, notes);
        case 'treemap-beta': return treemap(lines, title, notes);
        case 'mindmap': return mindmap(lines, title, notes);
        case 'timeline': return timeline(lines, title, notes);
        case 'journey': return journey(lines, title, notes);
        case 'gantt': return gantt(lines, title, notes);
        case 'gitGraph': return gitGraph(lines, title, notes);
        case 'block-beta':
        case 'block': return block(lines, title, notes);
        case 'packet-beta':
        case 'packet': return packet(lines, title, notes);
        case 'requirementDiagram': return requirement(lines, title, notes);
        case 'C4Context':
        case 'C4Container':
        case 'C4Component':
        case 'C4Dynamic':
        case 'C4Deployment': return c4(lines, title, notes);
        default: return { sbn: '', diagram: word, report: [...notes.list, { line: header.n, kind: 'unsupported', message: `The Mermaid "${word}" diagram is not supported yet` }] };
    }
}
export { fromStructurizr } from './structurizr/structurizr.js';
export { fromBpmn } from './bpmn/bpmn.js';
export { fromGraphMl } from './graphml/graphml.js';
export { fromDrawio } from './drawio/drawio.js';
export { fromIds, toIds } from './ids/ids.js';
export { fromCsvEvents, toCsvEvents, CSV_COLUMNS } from './eventlog/csv.js';
export { fromXes, toXes } from './eventlog/xes.js';
export { fromBcf, toBcf, derivedGuid } from './bcf/bcf.js';
export { readZip, writeZip, crc32, ZIP_LIMITS } from './zip.js';
//# sourceMappingURL=index.js.map