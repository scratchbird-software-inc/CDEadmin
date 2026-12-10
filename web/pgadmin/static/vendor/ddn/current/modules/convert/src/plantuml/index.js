// PlantUML → DDN. A file can hold several diagrams; one is converted (the first, or the one the caller names) and the others are
// reported. Each diagram kind has its own converter; meaning is carried and layout is DDN's.
import { Notes } from '../common.js';
import { detectKind, PLANTUML_KINDS, PLANTUML_UNSUPPORTED, prepare, splitBlocks } from './common.js';
import { fromPlantUmlSequence } from './sequence.js';
import { fromPlantUmlClass } from './class.js';
import { fromPlantUmlObject } from './object.js';
import { fromPlantUmlActivity } from './activity.js';
import { fromPlantUmlState } from './state.js';
import { fromPlantUmlUsecase } from './usecase.js';
import { fromPlantUmlComponent } from './component.js';
import { fromPlantUmlDeployment } from './deployment.js';
import { fromPlantUmlTiming } from './timing.js';
import { fromPlantUmlEr } from './er.js';
import { fromPlantUmlC4 } from './c4.js';
import { fromPlantUmlChen } from './chen.js';
import { fromPlantUmlMindmap } from './mindmap.js';
import { fromPlantUmlWbs } from './wbs.js';
import { fromPlantUmlGantt } from './gantt.js';
import { fromPlantUmlJson } from './json.js';
import { fromPlantUmlYaml } from './yaml.js';
import { fromPlantUmlNetwork } from './network.js';
import { fromPlantUmlSalt } from './salt.js';
import { fromPlantUmlEbnf } from './ebnf.js';
export { PLANTUML_KINDS, PLANTUML_UNSUPPORTED } from './common.js';
/** Convert one PlantUML diagram to DDN. Unsupported kinds return empty DDN with an explanation. */
export function fromPlantUml(text, options = {}) {
    const blocks = splitBlocks(String(text ?? ''));
    if (!blocks.length)
        return { ddn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: 'No PlantUML diagram found' }] };
    const wanted = Math.max(1, Math.floor(options.diagram ?? 1)), block = blocks[wanted - 1];
    if (!block)
        return { ddn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: `The file has ${blocks.length} diagram${blocks.length === 1 ? '' : 's'}; there is no diagram ${wanted}` }] };
    const notes = new Notes();
    blocks.forEach((other, i) => { if (i + 1 !== wanted)
        notes.unsupported(other.line, `Diagram ${i + 1} (@start${other.start}${other.name ? ' ' + other.name : ''}) is not converted: one diagram is converted at a time (this one is diagram ${wanted})`); });
    const prepared = prepare(block, notes);
    const kind = detectKind(block, prepared.lines) ?? (prepared.lines.length || block.start !== 'uml' ? undefined : 'sequence');
    if (!kind) {
        const word = block.start === 'uml' ? 'uml' : block.start;
        const known = PLANTUML_UNSUPPORTED.includes(word);
        return { ddn: '', diagram: word, report: [...notes.list, { line: block.line, kind: 'unsupported', message: known || block.start !== 'uml' ? `The PlantUML "@start${word}" diagram is not supported yet` : 'The kind of this PlantUML diagram could not be recognised' }] };
    }
    const context = { notes, kind, index: wanted, count: blocks.length, ...(prepared.title ? { title: prepared.title } : {}), ...(prepared.direction ? { direction: prepared.direction } : {}), ...(prepared.header ? { header: prepared.header } : {}), ...(prepared.footer ? { footer: prepared.footer } : {}), ...(prepared.includes ? { includes: prepared.includes } : {}) };
    if (!prepared.lines.length)
        return { ddn: '', diagram: kind, report: [...notes.list, { line: block.line, kind: 'unsupported', message: 'The PlantUML diagram is empty' }] };
    const lines = prepared.lines;
    switch (kind) {
        case 'sequence': return fromPlantUmlSequence(lines, context);
        case 'class': return fromPlantUmlClass(lines, context);
        case 'object': return fromPlantUmlObject(lines, context);
        case 'activity': return fromPlantUmlActivity(lines, context);
        case 'state': return fromPlantUmlState(lines, context);
        case 'usecase': return fromPlantUmlUsecase(lines, context);
        case 'component': return fromPlantUmlComponent(lines, context);
        case 'deployment': return fromPlantUmlDeployment(lines, context);
        case 'timing': return fromPlantUmlTiming(lines, context);
        case 'er': return fromPlantUmlEr(lines, context);
        case 'c4': return fromPlantUmlC4(lines, context);
        case 'chen': return fromPlantUmlChen(lines, context);
        case 'mindmap': return fromPlantUmlMindmap(lines, context);
        case 'wbs': return fromPlantUmlWbs(lines, context);
        case 'gantt': return fromPlantUmlGantt(lines, context);
        case 'json': return fromPlantUmlJson(lines, context);
        case 'yaml': return fromPlantUmlYaml(lines, context);
        case 'network': return fromPlantUmlNetwork(lines, context);
        case 'salt': return fromPlantUmlSalt(lines, context);
        case 'ebnf': return fromPlantUmlEbnf(lines, context);
    }
}
//# sourceMappingURL=index.js.map