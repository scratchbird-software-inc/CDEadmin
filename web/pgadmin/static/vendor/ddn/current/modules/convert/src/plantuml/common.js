// PlantUML text handling shared by every PlantUML converter: finding the diagrams in a file, and the preprocessor that
// removes what no diagram kind uses (comments, includes, macros, styling) so each converter reads only the diagram itself.
import { Notes } from '../common.js';
/** Cut a PlantUML file into its diagrams. Text with no @start line is one `@startuml` diagram, as PlantUML's own tools accept. */
export function splitBlocks(text) {
    const raw = text.replace(/^﻿/, '').replace(/\r\n?/g, '\n').split('\n');
    const blocks = [];
    let current;
    raw.forEach((textLine, i) => {
        const startTag = /^\s*@start(\w+)(?:\s+(.*?))?\s*$/i.exec(textLine);
        if (startTag && !current) {
            current = { start: startTag[1].toLowerCase(), ...(startTag[2] ? { name: startTag[2] } : {}), lines: [{ n: i + 1, text: textLine }], line: i + 1 };
            return;
        }
        if (current) {
            current.lines.push({ n: i + 1, text: textLine });
            if (/^\s*@end\w+\s*$/i.test(textLine)) {
                blocks.push(current);
                current = undefined;
            }
        }
    });
    if (current)
        blocks.push(current); // not closed: take what is there
    if (!blocks.length && text.trim())
        blocks.push({ start: 'uml', lines: raw.map((t, i) => ({ n: i + 1, text: t })), line: 1 });
    return blocks;
}
const unquote = (value) => { const t = value.trim(); return /^"[\s\S]*"$/.test(t) ? t.slice(1, -1) : t; };
/** Text with PlantUML's creole line breaks and markup turned into plain text for an SBN label. */
export const plain = (value) => unquote(value).replace(/\\n|<br\s*\/?>|%n\(\)/gi, ' ').replace(/<\/?(?:b|i|u|s|w|color(?::[^>]*)?|size(?::[^>]*)?|font(?::[^>]*)?|back(?::[^>]*)?|&[^>]*)>/gi, '').replace(/\*\*([^*]+)\*\*/g, '$1').replace(/\/\/([^/]+)\/\//g, '$1').replace(/__([^_]+)__/g, '$1').replace(/~~([^~]+)~~/g, '$1').replace(/\s+/g, ' ').trim();
/**
 * Clean one diagram's lines. Removes the @start/@end lines, `'` comments and `/' … '/` blocks, joins `\` continuations, and
 * reports (as dropped) everything a diagram kind cannot use: skinparam, !theme, hide/show, scale, legends, includes. Simple
 * `!define NAME value` macros are expanded; `!include`, `!if`, functions and procedures are reported, not run.
 */
export function prepare(block, notes) {
    // JSON, YAML and EBNF bodies are not PlantUML commands: keys such as `show`, `scale`, `legend`, a trailing backslash or
    // a single-quoted EBNF terminal belong to the data, so only the @start/@end lines are removed and blank lines are kept.
    if (block.start === 'json' || block.start === 'yaml' || block.start === 'ebnf') {
        const body = block.lines.filter(l => !/^\s*@(start|end)\w+/i.test(l.text));
        // EBNF keeps a one-line title (the only PlantUML command it shares); the rest of the body is the grammar.
        const titled = block.start === 'ebnf' ? body.find(l => /^\s*title\s+\S/i.test(l.text)) : undefined;
        return { lines: titled ? body.filter(l => l !== titled) : body, ...(titled ? { title: plain(titled.text.replace(/^\s*title\s+/i, '')) } : {}) };
    }
    const out = [];
    let title, direction, header, footer;
    const macros = new Map(), includes = [];
    let depth = 0;
    let blockComment = false, group, skin = 0;
    const joined = [];
    // Line continuations: a trailing backslash joins the next line.
    for (const line of block.lines) {
        const previous = joined.at(-1);
        if (previous && previous.text.endsWith('\\') && !previous.text.endsWith('\\\\'))
            joined[joined.length - 1] = { n: previous.n, text: previous.text.slice(0, -1) + line.text.trim() };
        else
            joined.push(line);
    }
    for (const { n, text: original } of joined) {
        let text = original;
        if (blockComment) {
            const end = text.indexOf("'/");
            if (end < 0)
                continue;
            text = text.slice(end + 2);
            blockComment = false;
        }
        for (;;) {
            const open = text.indexOf("/'");
            if (open < 0)
                break;
            const end = text.indexOf("'/", open + 2);
            if (end < 0) {
                text = text.slice(0, open);
                blockComment = true;
                break;
            }
            text = text.slice(0, open) + ' ' + text.slice(end + 2);
        }
        // A line comment starts with ' (not inside quotes).
        if (/^\s*'/.test(text))
            continue;
        text = text.replace(/\s+'[^"']*$/, '');
        const t = text.trim();
        if (!t)
            continue;
        if (/^@(start|end)\w+/i.test(t))
            continue;
        if (group) {
            if (group.end.test(t)) {
                if (group.word === 'title')
                    title = group.lines.join(' ').trim();
                else if (group.word === 'header')
                    header = group.lines.join(' ');
                else if (group.word === 'footer')
                    footer = group.lines.join(' ');
                else
                    notes.dropped(group.line, `${group.word} block not carried`);
                group = undefined;
            }
            else
                group.lines.push(plain(t));
            continue;
        }
        if (skin) {
            skin += (t.match(/\{/g)?.length ?? 0) - (t.match(/\}/g)?.length ?? 0);
            if (skin <= 0)
                skin = 0;
            continue;
        }
        let m;
        if ((m = /^title\s+(.+)$/i.exec(t))) {
            title = plain(m[1]);
            continue;
        }
        if (depth > 0 && /^(title|header|footer|legend|caption)\s*$/i.test(t)) {
            out.push({ n, text });
            continue;
        }
        if (/^title\s*$/i.test(t)) {
            group = { word: 'title', end: /^end\s*title$/i, lines: [], line: n };
            continue;
        }
        if ((m = /^(header|footer)\s+(.+)$/i.exec(t))) {
            if (m[1].toLowerCase() === 'header')
                header = plain(m[2]);
            else
                footer = plain(m[2]);
            continue;
        }
        if (/^(header|footer)\s*$/i.test(t)) {
            group = { word: t.toLowerCase(), end: /^end\s*(header|footer)$/i, lines: [], line: n };
            continue;
        }
        if (/^(legend|caption)\b/i.test(t)) {
            if (/^legend\b/i.test(t) && !/^legend\s+\S.*\bend\s*legend$/i.test(t))
                group = { word: 'legend', end: /^end\s*legend$/i, lines: [], line: n };
            else if (/^caption\s+\S/i.test(t))
                notes.dropped(n, 'Caption not carried');
            continue;
        }
        if (/^skinparam\b/i.test(t)) {
            const open = (t.match(/\{/g)?.length ?? 0) - (t.match(/\}/g)?.length ?? 0);
            if (open > 0)
                skin = open;
            notes.dropped(n, 'skinparam styling not carried (SBN styles by diagram type and your own settings)');
            continue;
        }
        if (/^!(theme|pragma|style|startsub|endsub|import|assert|log|dump_memory|local|unquoted|return)\b/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        if (/^<style>/i.test(t)) {
            notes.dropped(n, 'A <style> block is not carried');
            group = { word: 'style', end: /^<\/style>$/i, lines: [], line: n };
            continue;
        }
        if ((m = /^!include(?:url)?\s+.*?\b(C4(?:_\w+)?)(?:\.puml)?\s*>?\s*$/i.exec(t))) {
            includes.push(m[1]);
            continue;
        }
        if (/^!(include|includeurl|include_many|include_once|includesub)\b/i.test(t)) {
            notes.unsupported(n, `"${t.split(/\s/)[0]}" is not followed: the included text is not available, so what it defines is missing`);
            continue;
        }
        if ((m = /^!define\s+(\w+)\s+(.*)$/.exec(t))) {
            macros.set(m[1], m[2].trim());
            continue;
        }
        if (/^!(if|ifdef|ifndef|else|elseif|endif|while|endwhile|function|procedure|endfunction|endprocedure|\$\w+)/i.test(t) || /^!\$\w+\s*=/.test(t)) {
            notes.unsupported(n, `Preprocessor "${t.split(/\s/)[0]}" is not run`);
            continue;
        }
        if (/^(hide|show|remove|restore)\b/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" display setting not carried`);
            continue;
        }
        if (/^(scale|rotate|allow_mixing|allowmixing|set\s+namespaceSeparator|set\s+separator|mainframe|footbox|newpage)\b/i.test(t) && !/^newpage\b/i.test(t) || /^(scale|rotate)\b/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        if (/^left\s+to\s+right\s+direction$/i.test(t)) {
            direction = 'right';
            continue;
        }
        if (/^top\s+to\s+bottom\s+direction$/i.test(t)) {
            direction = 'down';
            continue;
        }
        for (const [name, value] of macros)
            text = text.replace(new RegExp(`\\b${name}\\b`, 'g'), value);
        depth = Math.max(0, depth + (t.match(/\{/g)?.length ?? 0) - (t.match(/\}/g)?.length ?? 0));
        out.push({ n, text });
    }
    if (group)
        notes.unsupported(group.line, `A ${group.word} block is not closed`);
    return { lines: out, ...(includes.length ? { includes } : {}), ...(title ? { title } : {}), ...(direction ? { direction } : {}), ...(header ? { header } : {}), ...(footer ? { footer } : {}) };
}
/** The diagram kinds this converter reads. A converter file exists for each. */
export const PLANTUML_KINDS = ['sequence', 'class', 'object', 'activity', 'state', 'usecase', 'component', 'deployment', 'timing', 'er', 'c4', 'chen', 'mindmap', 'wbs', 'gantt', 'json', 'yaml', 'network', 'salt', 'ebnf'];
/** PlantUML diagram types that have no SBN counterpart; reported, never guessed. */
export const PLANTUML_UNSUPPORTED = ['archimate', 'ditaa', 'dot', 'jcckit', 'latex', 'math', 'regex', 'files', 'wire', 'chronology', 'board', 'git', 'hcl', 'creole', 'def', 'flow', 'cmapx', 'bpm', 'packet', 'pie', 'quadrant', 'kanban'];
const START_TAGS = { mindmap: 'mindmap', wbs: 'wbs', gantt: 'gantt', json: 'json', yaml: 'yaml', nwdiag: 'network', salt: 'salt', ebnf: 'ebnf', chen: 'chen', chronology: 'gantt' };
/** Which kind a diagram is: the @start tag names most; @startuml diagrams are told apart by their content. */
export function detectKind(block, lines) {
    const tagged = START_TAGS[block.start];
    if (tagged)
        return tagged;
    if (block.start !== 'uml')
        return undefined;
    const has = (re) => lines.some(l => re.test(l.text.trim()));
    if (has(/^nwdiag\s*\{?$/i))
        return 'network';
    if (has(/^salt\s*$/i))
        return 'salt';
    if (has(/\bC4_\w+/) || has(/^(Person|System|Container|Component|Boundary|Enterprise_Boundary|System_Boundary|Container_Boundary|Deployment_Node|Node)(_Ext|Db|Queue|_Ext)?\s*\(/))
        return 'c4';
    // Object and map lines belong to an object diagram, even when it also uses class words (the converter reports what it cannot carry).
    if (has(/^(object|map)\s+\S/i))
        return 'object';
    // `interface` is a class-diagram word and a component-diagram word: components and nodes in the file decide.
    const componentSigns = has(/^(component|portin|portout|port)\s+\S/i) || has(/^\[[^\]]+\](\s+as\s+\S+)?/) || has(/^\(\)\s+\S/), deploymentSigns = has(/^(node|cloud|artifact|folder|frame|storage|stack|file|card)\s+\S/i);
    if (has(/^(abstract\s+class|abstract|class|enum|annotation|protocol|struct|exception|metaclass|stereotype|diamond|circle)\s+\S/i) || (!componentSigns && !deploymentSigns && has(/^interface\s+\S/i)))
        return 'class';
    if ((has(/^entity\s+\S+.*\{\s*$/i) || has(/^entity\s+\S+/i) && has(/[|}o][|o]--[|o{]|[|}][|o]\.\.|--[|o{]/)) && !has(/^(participant|actor|boundary|control|database|collections|queue)\s+\S/i))
        return 'er';
    if (has(/^(robust|concise|clock|binary|analog)\s+"/i) || has(/^@\d|^@\+?\d/))
        return 'timing';
    if (has(/^state\s+\S/i) || has(/\[\*\]/) || has(/^\[H\*?\]/))
        return 'state';
    // A bare `end` closes alt/loop/par frames in a sequence diagram as well as ending an activity: sequence signs decide first.
    const sequenceSigns = has(/^(participant|actor|boundary|control|entity|database|collections|queue)\s+\S/i) || has(/^[^:(\[|\s]\S*.*\s*(<?-+>>?|<?\.+>>?|-+\\\\|-+x|-+o)\s*\S.*:/) || has(/^(autonumber|activate|deactivate|return)\b/i);
    const useCaseSigns = (has(/^actor\s+\S/i) && has(/^(rectangle|package)\b[^{]*\{/i) && !has(/^\S.*(<?-+>>?|<?\.+>>?)\s*\S.*:/)) || has(/^usecase\s+\S/i) || has(/(--|\.\.|->|<-|=>)\s*\([^()]+\)/) || has(/\([^()]+\)\s*(--|\.\.|->|<-|=>)/) || has(/^\(.+\)(\s+as\s+\S+)?\s*$/) || has(/^:[^:]+:(\s+as\s+\S+)?/);
    if (sequenceSigns && !useCaseSigns && !deploymentSigns && !componentSigns && !has(/^(start|stop)\s*$/i) && !has(/^:.*;\s*$/))
        return 'sequence';
    if (has(/^(start|stop|end|detach|kill)\s*$/i) || has(/^:.*;\s*$/) || has(/^\(\*(top)?\)/) || has(/^(partition|swimlane)\b/i) || has(/^(repeat|fork|split)\b/i) || has(/^(if|while|switch)\s*\(.*\)/i) || has(/^\|[^|]+\|/))
        return 'activity';
    if (useCaseSigns || has(/^usecase\s+\S/i) || has(/(--|\.\.|->|<-|=>)\s*\([^()]+\)/) || has(/\([^()]+\)\s*(--|\.\.|->|<-|=>)/) || has(/^\(.+\)(\s+as\s+\S+)?\s*$/) || has(/^:[^:]+:(\s+as\s+\S+)?(\s*(<<.*>>|--|\.\.|->|<-).*)?$/) || has(/^(rectangle|package)\b[^{]*\{/) && has(/^\s*\(.+\)/))
        return 'usecase';
    // Deployment-only words decide for deployment; grouping words (node, cloud, folder, frame) also appear in component diagrams.
    if (has(/^(artifact|storage|stack|file|card)\s+\S/i) || deploymentSigns && !componentSigns && !has(/^interface\s+\S/i))
        return 'deployment';
    if (componentSigns || has(/^interface\s+\S/i))
        return 'component';
    if (deploymentSigns)
        return 'deployment';
    if (has(/^(participant|actor|boundary|control|entity|database|collections|queue)\s+\S/i) || has(/^\S.*\s*(<?-+>>?|<?\.+>>?|-+\\\\|-+x|-+o)\s*\S.*:/))
        return 'sequence';
    if (has(/^(rectangle|card|agent|person|process|label|hexagon|archimate)\s+\S/i))
        return 'deployment';
    if (has(/^\S+\s*(-+|\.+|=+)(>|\|>|\*|o)?\s*\S+/))
        return 'class';
    return undefined;
}
//# sourceMappingURL=common.js.map