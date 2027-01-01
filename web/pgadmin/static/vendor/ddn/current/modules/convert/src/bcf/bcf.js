// BCF (buildingSMART BIM Collaboration Format) <-> bim.issues@1. A .bcfzip package (a zip with one folder per topic, each holding
// markup.bcf, plus bcf.version and project.bcfp) is read into one bim.issues@1 view, and such a view is written back as a BCF 3.0
// package. SBN holds what the rules of bim.issues@1 hold (standard/codex/BIM-ISSUES-RULES.md): topics, comments, referenced
// components, viewpoints and attachments as names and words. Camera data, snapshot images, labels, descriptions and the like are
// not held: on import each is reported as left out, with the file names; on export no viewpoint is written. Never throws.
import { Notes, Writer, q } from '../common.js';
import { attr, kid, kids, parseXml, textOf } from '../bpmn/xml.js';
import { readZip, writeZip } from '../zip.js';
import { readSbn } from '../sbn-read.js';
import { computeBcf, isBcfGuid, parseBcfTime } from '../../../profiles/src/bcf.js';
const asRec = (v) => typeof v === 'object' && v !== null && !Array.isArray(v) ? v : {};
const PROFILE = 'bim.issues@1';
const MAX_TEXT = 4000, MAX_LIST = 25;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const decoder = new TextDecoder('utf-8');
const clip = (value) => value.length > MAX_TEXT ? value.slice(0, MAX_TEXT) : value;
const flat = (value) => clip(value.replace(/\s+/g, ' ').trim());
const two = (n) => String(n).padStart(2, '0');
/** What each thing is, once and counted: the report says "n times, the first in path line". */
class Tally {
    map = new Map();
    add(label, path, line, name, kind = 'dropped') {
        const item = this.map.get(label) ?? { count: 0, line, path, names: [], kind };
        item.count++;
        if (name !== undefined && !item.names.includes(name))
            item.names.push(name);
        this.map.set(label, item);
    }
    flush(notes) {
        for (const [label, item] of this.map) {
            const where = item.count === 1 ? ` (${item.path}${item.line ? ' line ' + item.line : ''})` : ` (${item.count} places, the first in ${item.path}${item.line ? ' line ' + item.line : ''})`;
            const names = item.names.length ? ': ' + item.names.slice(0, MAX_LIST).join(', ') + (item.names.length > MAX_LIST ? `, and ${item.names.length - MAX_LIST} more` : '') : '';
            notes.list.push({ line: item.line, kind: item.kind, message: label + where + names });
        }
    }
}
// ----- Time -----
/**
 * A BCF time (an xs:dateTime: a zone, a fraction of a second) as an SBN time (no zone: `YYYY-MM-DD`, `YYYY-MM-DDThh:mm` or `...:ss`).
 * A zone is applied and dropped, so the time is UTC; a fraction is dropped; `:00` seconds are left out; a time of exactly 00:00 is a date alone. Undefined when it does not read.
 */
function sbnTime(raw, flags) {
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[Tt ](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?)?\s*(Z|z|[+-]\d{2}(?::?\d{2})?)?$/.exec(raw.trim());
    if (!m)
        return undefined;
    let y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]), h = Number(m[4] ?? 0), mi = Number(m[5] ?? 0);
    const s = Number(m[6] ?? 0), zone = m[8];
    if (m[7])
        flags.fraction = true;
    if (zone && zone.toUpperCase() !== 'Z') {
        const sign = zone[0] === '-' ? -1 : 1, digits = zone.slice(1).replace(':', ''), minutes = Number(digits.slice(0, 2)) * 60 + Number(digits.slice(2) || 0);
        if (minutes) {
            const t = new Date(Date.UTC(y, mo - 1, d, h, mi, s) - sign * minutes * 60000);
            y = t.getUTCFullYear();
            mo = t.getUTCMonth() + 1;
            d = t.getUTCDate();
            h = t.getUTCHours();
            mi = t.getUTCMinutes();
            flags.zone = true;
        }
    }
    const date = `${String(y).padStart(4, '0')}-${two(mo)}-${two(d)}`;
    const out = m[4] === undefined ? date : !h && !mi && !s ? date : s ? `${date}T${two(h)}:${two(mi)}:${two(s)}` : `${date}T${two(h)}:${two(mi)}`;
    return parseBcfTime(out) ? out : undefined;
}
const bad = (message, notes = new Notes()) => ({ sbn: '', diagram: 'bcf', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
/** Read a BCF package (3.0; 2.0 and 2.1 too, reported) into SBN text. `input` is the bytes of the .bcfzip file. Never throws. */
export function fromBcf(input) {
    const notes = new Notes(), tally = new Tally();
    try {
        const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
        if (!bytes.length)
            return bad('No BCF package found (the file is empty)');
        const zip = readZip(bytes);
        if (zip.error)
            return bad(zip.error);
        const files = new Map(zip.entries.filter(e => !e.directory).map(e => [e.name, e]));
        const used = new Set();
        const xml = (name) => {
            const entry = files.get(name);
            if (!entry)
                return { root: undefined, path: name };
            used.add(name);
            const parsed = parseXml(decoder.decode(entry.bytes));
            for (const p of parsed.problems)
                notes.unsupported(p.line, `${name}: ${p.message}`);
            return { root: parsed.root, path: name };
        };
        // The version.
        const versionFile = xml('bcf.version').root;
        const versionId = versionFile ? attr(versionFile, 'VersionId') ?? textOf(kid(versionFile, 'DetailedVersion')) : undefined;
        let two1 = false;
        if (!versionFile)
            notes.approximated(0, 'The package has no bcf.version file; it is read as BCF 3.0');
        else if (versionId && /^3(\.|$)/.test(versionId)) { /* 3.x */ }
        else if (versionId && /^2\.[01](\.|$)/.test(versionId)) {
            two1 = true;
            notes.approximated(versionFile.line, `This is a BCF ${versionId} package. It is read as far as it matches BCF 3.0 (topics, comments, viewpoints, document references); anything else is reported. SBN writes BCF 3.0 only`);
        }
        else
            return bad(`BCF version "${versionId ?? ''}" is not supported (BCF 3.0 is read, and 2.0 and 2.1 with a note)`, notes);
        // The project's name becomes the title of the view.
        const projectRoot = xml('project.bcfp').root, projectName = projectRoot ? textOf(kid(kid(projectRoot, 'Project') ?? projectRoot, 'Name')) : '';
        // Documents named by guid (BCF 3.0 documents.xml).
        const documents = new Map();
        const docsRoot = xml('documents.xml').root;
        if (docsRoot)
            for (const d of docsRoot.children.flatMap(c => c.local === 'Document' ? [c] : c.children.filter(x => x.local === 'Document'))) {
                const g = attr(d, 'Guid');
                if (g)
                    documents.set(g, textOf(kid(d, 'Filename')));
            }
        const folders = [...files.keys()].filter(n => /(^|\/)markup\.bcf$/.test(n) && n.split('/').length === 2);
        const deeper = [...files.keys()].filter(n => /(^|\/)markup\.bcf$/.test(n) && n.split('/').length !== 2);
        for (const n of deeper)
            notes.unsupported(0, `${n} is not in a topic folder directly under the top of the package; it is not read`);
        if (!folders.length)
            return bad('The package has no topic (no folder with a markup.bcf file)', notes);
        const flags = { zone: false, fraction: false };
        let flattened = false;
        const read = (node) => { if (!node)
            return ''; const raw = node.text.trim(); if (/\s*\n\s*/.test(raw))
            flattened = true; return flat(raw); };
        const topics = [];
        const guidKey = new Set();
        for (const path of folders) {
            const folder = path.slice(0, path.indexOf('/'));
            const { root } = xml(path);
            if (!root || root.local !== 'Markup') {
                notes.unsupported(root?.line ?? 0, `${path} is not BCF markup (no <Markup> element); the topic is not read`);
                continue;
            }
            const topic = kid(root, 'Topic');
            if (!topic) {
                notes.unsupported(root.line, `${path} has no <Topic>; it is not read`);
                continue;
            }
            const t = { guid: attr(topic, 'Guid') ?? folder, title: read(kid(topic, 'Title')), status: flat(attr(topic, 'TopicStatus') ?? ''), priority: read(kid(topic, 'Priority')), type: flat(attr(topic, 'TopicType') ?? ''), assigned: read(kid(topic, 'AssignedTo')), creator: read(kid(topic, 'CreationAuthor')), created: '', due: '', comments: [], components: [], viewpoints: [], attachments: [] };
            if (guidKey.has(t.guid)) {
                notes.unsupported(topic.line, `${path}: the topic Guid ${t.guid} is used twice; the second topic is read under another name`);
                t.guid = `${t.guid} (${folder})`;
            }
            guidKey.add(t.guid);
            const time = (node, what) => {
                if (!node || !node.text.trim())
                    return '';
                const out = sbnTime(node.text, flags);
                if (out === undefined) {
                    notes.dropped(node.line, `${path}: ${what} "${node.text.trim().slice(0, 40)}" is not a time SBN can read (it is left out)`);
                    return '';
                }
                return out;
            };
            t.created = time(kid(topic, 'CreationDate'), 'CreationDate');
            t.due = time(kid(topic, 'DueDate'), 'DueDate');
            // What SBN does not hold, once for each kind.
            const drop = (local, label) => { for (const n of kids(topic, local))
                if (n.children.length || n.text.trim() || Object.keys(n.attrs).length)
                    tally.add(label, path, n.line); };
            drop('Description', 'Topic descriptions are not carried (SBN topics hold no description)');
            drop('Labels', 'Topic labels are not carried (SBN topics hold none)');
            drop('Label', 'Topic labels are not carried (SBN topics hold none)');
            drop('Stage', 'Topic stages are not carried');
            drop('Index', 'Topic indexes are not carried');
            drop('ReferenceLinks', 'Topic reference links are not carried');
            drop('ReferenceLink', 'Topic reference links are not carried');
            drop('ModifiedDate', 'Modified dates and authors are not carried');
            drop('ModifiedAuthor', 'Modified dates and authors are not carried');
            drop('BimSnippet', 'BIM snippets are not carried');
            drop('RelatedTopics', 'Related topics are not carried');
            drop('RelatedTopic', 'Related topics are not carried');
            if (attr(topic, 'ServerAssignedId'))
                tally.add('Server-assigned ids are not carried', path, topic.line);
            if (kid(root, 'Header'))
                tally.add('The Header (the IFC files the topic refers to) is not carried', path, kid(root, 'Header').line);
            // Comments: BCF 3.0 inside <Comments>; BCF 2.x as <Comment> next to <Topic>.
            const commentNodes = [...kids(topic, 'Comments').flatMap(c => kids(c, 'Comment')), ...kids(root, 'Comment')];
            for (const c of commentNodes) {
                const text = read(kid(c, 'Comment'));
                if (!text) {
                    tally.add('Comments with no text (BCF uses them to attach a viewpoint) are left out', path, c.line);
                    continue;
                }
                t.comments.push({ guid: attr(c, 'Guid') ?? '', text, author: read(kid(c, 'Author')), at: time(kid(c, 'Date'), 'Date') });
                if (kid(c, 'Viewpoint'))
                    tally.add('The link from a comment to a viewpoint is not carried', path, c.line);
                if (kid(c, 'ModifiedDate') || kid(c, 'ModifiedAuthor'))
                    tally.add('Modified dates and authors are not carried', path, c.line);
            }
            // Viewpoints: BCF 3.0 <Viewpoints><ViewPoint>; BCF 2.x <Viewpoints Guid> next to <Topic>.
            const vpNodes = [...kids(topic, 'Viewpoints').flatMap(v => kids(v, 'ViewPoint')), ...kids(root, 'Viewpoints').flatMap(v => v.children.some(c => c.local === 'ViewPoint') ? kids(v, 'ViewPoint') : [v])];
            const seenComponent = new Set();
            for (const v of vpNodes) {
                const file = read(kid(v, 'Viewpoint')), snapshot = read(kid(v, 'Snapshot'));
                const vguid = attr(v, 'Guid') ?? '';
                if (snapshot) {
                    t.viewpoints.push({ guid: vguid, snapshot });
                    used.add(`${folder}/${snapshot}`);
                    tally.add('Snapshot images are not read; the viewpoint keeps only the file name', path, v.line, `${folder}/${snapshot}`);
                }
                else
                    tally.add('Viewpoints with no snapshot are left out (SBN lists a viewpoint by its snapshot file)', path, v.line, file ? `${folder}/${file}` : vguid);
                if (file) {
                    const entry = files.get(`${folder}/${file}`);
                    if (!entry) {
                        notes.dropped(v.line, `${path}: the viewpoint file ${folder}/${file} is listed but is not in the package`);
                        continue;
                    }
                    used.add(entry.name);
                    const info = parseXml(decoder.decode(entry.bytes));
                    for (const p of info.problems)
                        notes.unsupported(p.line, `${entry.name}: ${p.message}`);
                    const components = info.root ? info.root.children.filter(c => c.local === 'Components').flatMap(c => c.children) : [];
                    const selected = components.flatMap(c => c.local === 'Selection' ? kids(c, 'Component') : c.local === 'Component' && two1 && /^true$/i.test(attr(c, 'Selected') ?? '') ? [c] : []);
                    for (const c of selected) {
                        const guid = attr(c, 'IfcGuid') ?? '';
                        if (!isBcfGuid(guid)) {
                            tally.add('A selected component with no valid IfcGuid is left out (SBN identifies components by IfcGuid)', entry.name, c.line);
                            continue;
                        }
                        if (seenComponent.has(guid)) {
                            tally.add('A component selected in more than one viewpoint of a topic is kept once', entry.name, c.line);
                            continue;
                        }
                        seenComponent.add(guid);
                        t.components.push({ guid });
                    }
                    if (info.root && info.root.children.some(c => /Camera$/.test(c.local)))
                        tally.add('Viewpoint camera data is not carried', entry.name, info.root.line, entry.name);
                    if (components.some(c => c.local === 'Visibility' || c.local === 'Coloring'))
                        tally.add('Component visibility and colouring are not carried', entry.name, info.root.line);
                    if (info.root && info.root.children.some(c => ['Lines', 'ClippingPlanes', 'Bitmaps'].includes(c.local)))
                        tally.add('Viewpoint lines, clipping planes and bitmaps are not carried', entry.name, info.root.line);
                }
            }
            // Documents.
            let n = 0;
            for (const d of [...kids(topic, 'DocumentReferences').flatMap(x => kids(x, 'DocumentReference')), ...kids(topic, 'DocumentReference')]) {
                const guid = attr(d, 'Guid') ?? '', ref = read(kid(d, 'Url')) || read(kid(d, 'ReferencedDocument')), docGuid = read(kid(d, 'DocumentGuid'));
                const file = ref || documents.get(docGuid) || docGuid;
                if (!file) {
                    notes.dropped(d.line, `${path}: a document reference names no file and is left out`);
                    continue;
                }
                t.attachments.push({ guid: guid || `${t.guid}/d${++n}`, file, title: read(kid(d, 'Description')) });
            }
            if (!t.title)
                notes.approximated(topic.line, `${path}: the topic has no title (the verifier will say so)`);
            topics.push(t);
        }
        if (!topics.length)
            return bad('The package has no topic that could be read', notes);
        // Everything else in the package.
        const rest = [...files.keys()].filter(n => !used.has(n));
        const images = rest.filter(n => /\.(png|jpe?g)$/i.test(n)), others = rest.filter(n => !/\.(png|jpe?g)$/i.test(n));
        const list = (names) => names.slice(0, MAX_LIST).join(', ') + (names.length > MAX_LIST ? `, and ${names.length - MAX_LIST} more` : '');
        if (images.length)
            notes.dropped(0, `Snapshot images not read (${images.length}): ${list(images)}`);
        if (others.length)
            notes.dropped(0, `Other files in the package not read (${others.length}): ${list(others)}`);
        tally.flush(notes);
        if (flags.zone)
            notes.approximated(0, 'BCF times carry a time zone and SBN times do not: a time with an offset is converted to UTC and written without the zone, and a time ending in Z is written as is');
        if (flags.fraction)
            notes.approximated(0, 'Fractions of a second are dropped');
        if (flattened)
            notes.approximated(0, 'Text over several lines is joined into one line (an SBN title is one line)');
        if (topics.length > 40)
            notes.approximated(0, `The package has ${topics.length} topics. SBN draws at most 40 as cards and lists the rest under the picture (the verifier warns); all are kept`);
        // Write the SBN.
        const w = new Writer();
        w.line(0, 'version sbnd_v1.00').blank();
        w.line(0, `view ${q('Issues')} as ${PROFILE}`).line(1, 'with').line(2, 'id "issues"').line(2, 'title ' + q(flat(projectName) || 'BCF issues'));
        const used2 = new Set();
        const unique = (name) => { let n = name || 'item', i = 2; while (used2.has(n))
            n = `${name} ${i++}`; used2.add(n); return n; };
        const head = (depth, name, role, title) => { w.line(depth, `element ${q(unique(name))} as ${role}${title ? ' : ' + q(title) : ''}`); w.line(depth + 1, 'with'); };
        const meta = (depth, key, value) => { if (value)
            w.line(depth, `metadata.x_bcf.${key} ${q(value)}`); };
        for (const t of topics) {
            head(1, t.guid, 'container', t.title);
            meta(3, 'kind', 'topic');
            meta(3, 'status', t.status);
            meta(3, 'priority', t.priority);
            meta(3, 'topic_type', t.type);
            meta(3, 'assigned_to', t.assigned);
            meta(3, 'due', t.due);
            meta(3, 'creator', t.creator);
            meta(3, 'created', t.created);
            for (const c of t.comments) {
                head(2, c.guid || `${t.guid}/c`, 'object', c.text);
                meta(4, 'kind', 'comment');
                meta(4, 'author', c.author);
                meta(4, 'at', c.at);
            }
            t.components.forEach((k, i) => { head(2, `${t.guid}/k${i + 1}`, 'object', k.guid); meta(4, 'kind', 'component'); meta(4, 'ifc_guid', k.guid); });
            for (const v of t.viewpoints) {
                head(2, v.guid || `${t.guid}/v`, 'object', '');
                meta(4, 'kind', 'viewpoint');
                meta(4, 'snapshot', v.snapshot);
            }
            for (const a of t.attachments) {
                head(2, a.guid, 'object', a.title);
                meta(4, 'kind', 'attachment');
                meta(4, 'file', a.file);
                meta(4, 'supported', 'no');
                meta(4, 'reason', 'A BCF document is not read or kept by SBN; only its name is listed.');
            }
        }
        if (topics.some(t => t.attachments.length))
            notes.approximated(0, 'Documents are listed as attachments marked not supported (SBN keeps the name and the reason, not the file)');
        return { sbn: w.toString(), diagram: 'bcf', profile: PROFILE, report: notes.list };
    }
    catch (error) {
        return bad('The package could not be read: ' + (error instanceof Error ? error.message : String(error)), notes);
    }
}
const FNV = (text, seed) => { let h = seed >>> 0; for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
} return h >>> 0; };
/** A GUID that depends only on the text given (so exporting the same SBN twice gives the same bytes); it is shaped like a version 4 UUID but is not random. */
export function derivedGuid(text) {
    const hex = [0x811c9dc5, 0x9e3779b9, 0x85ebca6b, 0xc2b2ae35].map(seed => FNV(text, seed).toString(16).padStart(8, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-4${hex.slice(13, 16)}-${'89ab'[parseInt(hex[16], 16) & 3]}${hex.slice(17, 20)}-${hex.slice(20, 32)}`;
}
const esc = (value) => value.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f￾￿]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const bcfDate = (written, fallback) => { const t = parseBcfTime(written); return t ? (/T/.test(written) ? written.length === 16 ? written + ':00' : written : written + 'T00:00:00') + 'Z' : fallback; };
const EPOCH = '1970-01-01T00:00:00Z';
/** Write one bim.issues@1 view of SBN text as a BCF 3.0 package (a .bcfzip, stored entries). Never throws. */
export function toBcf(sbn, options = {}) {
    const notes = new Notes();
    const none = (message) => ({ bytes: new Uint8Array(0), report: [...notes.list, { line: 0, kind: 'unsupported', message }], topics: 0 });
    try {
        const text = String(sbn ?? '');
        if (!text.trim())
            return none('No SBN text to export');
        const read = readSbn(text);
        for (const p of read.problems.slice(0, 5))
            notes.approximated(p.line, p.message + ' (this exporter reads only the lines a bim.issues@1 view uses)');
        const views = read.views.filter(v => v.profile === PROFILE);
        if (!views.length)
            return none('The SBN has no ' + PROFILE + ' view to export (BCF holds BIM issues)');
        const wanted = options.view ?? 1;
        let index = typeof wanted === 'number' ? wanted - 1 : views.findIndex(v => v.id === wanted || v.name === wanted);
        if (typeof wanted === 'string' && index < 0 && /^\d+$/.test(wanted))
            index = Number(wanted) - 1;
        const view = views[index];
        if (!view)
            return none(`The SBN has ${views.length} ${PROFILE} view${views.length === 1 ? '' : 's'}; there is no view ${String(wanted)}`);
        if (views.length > 1)
            notes.approximated(0, `The SBN has ${views.length} ${PROFILE} views; only view ${index + 1} is written (a BCF package is one project)`);
        const nodes = view.elements;
        const key = (n) => n.id;
        const meta = (n) => Object.fromEntries(Object.entries(asRec(asRec(n.props.metadata).x_bcf)).map(([k, v]) => [k, typeof v === 'number' || typeof v === 'boolean' ? String(v) : v]));
        const members = (n) => [...n.members];
        const title = (n) => n.title;
        const byKey = new Map(nodes.map(n => [key(n), n]));
        const topicsIn = nodes.filter(n => n.role === 'container').map(c => { const x = meta(c); return { key: key(c), title: title(c) || c.name, kind: x.kind, status: x.status, priority: x.priority, topicType: x.topic_type, assignedTo: x.assigned_to, due: x.due, creator: x.creator, created: x.created, members: members(c) }; });
        const objectsIn = nodes.filter(n => n.role === 'object').map(n => { const x = meta(n); return { key: key(n), title: title(n), kind: x.kind, author: x.author, at: x.at, ifcGuid: x.ifc_guid, snapshot: x.snapshot, note: x.note, file: x.file, supported: x.supported, reason: x.reason, members: members(n) }; });
        const result = computeBcf(topicsIn, objectsIn);
        for (const issue of result.issues)
            notes.approximated(0, `The SBN has a problem (${issue.code}): ${issue.message}. It is written as it stands`);
        if (!result.topics.length)
            return none('The view has no topic to export');
        const guidOf = (k, what, extra) => { const name = byKey.get(k)?.name ?? ''; return UUID.test(name) ? name : derivedGuid(`${what}\0${name}\0${extra}`); };
        const tally = new Tally();
        const zipItems = [];
        const encoder = new TextEncoder();
        const put = (name, body) => { zipItems.push({ name, bytes: encoder.encode(body) }); };
        const head = '<?xml version="1.0" encoding="UTF-8"?>\n';
        const viewTitle = view.title || view.name;
        put('bcf.version', head + '<Version VersionId="3.0"/>\n');
        put('project.bcfp', head + `<ProjectInfo>\n  <Project ProjectId="${derivedGuid('project\0' + view.id + '\0' + viewTitle)}">\n    <Name>${esc(viewTitle || 'SBN issues')}</Name>\n  </Project>\n</ProjectInfo>\n`);
        let comments = 0, components = 0, viewpoints = 0, attachments = 0;
        const used = new Set();
        const unique = (guid, what) => { let g = guid, i = 2; while (used.has(g))
            g = derivedGuid(`${what}\0${guid}\0${i++}`); used.add(g); return g; };
        for (const t of result.topics) {
            const guid = unique(guidOf(t.key, 'topic', t.title + '\0' + t.created), 'topic');
            const x = [];
            if (!t.status)
                tally.add('A topic with no status is written with an empty TopicStatus (BCF requires the attribute)', 'topics', 0, undefined, 'approximated');
            if (!t.topicType)
                tally.add('A topic with no type is written with an empty TopicType (BCF requires the attribute)', 'topics', 0, undefined, 'approximated');
            if (!t.created)
                tally.add(`A topic with no created time is written with the date ${EPOCH} (BCF requires one)`, 'topics', 0, undefined, 'approximated');
            if (!t.creator)
                tally.add('A topic with no creator is written with an empty CreationAuthor (BCF requires one)', 'topics', 0, undefined, 'approximated');
            x.push(`    <Title>${esc(t.title)}</Title>`);
            if (t.priority)
                x.push(`    <Priority>${esc(t.priority)}</Priority>`);
            x.push(`    <CreationDate>${bcfDate(t.created, EPOCH)}</CreationDate>`, `    <CreationAuthor>${esc(t.creator)}</CreationAuthor>`);
            if (t.due && parseBcfTime(t.due))
                x.push(`    <DueDate>${bcfDate(t.due, '')}</DueDate>`);
            else if (t.due)
                tally.add('A due time that does not read is not written', 'topics', 0, undefined, 'dropped');
            if (t.assignedTo)
                x.push(`    <AssignedTo>${esc(t.assignedTo)}</AssignedTo>`);
            if (t.attachments.length) {
                x.push('    <DocumentReferences>');
                for (const a of t.attachments) {
                    attachments++;
                    x.push(`      <DocumentReference Guid="${unique(guidOf(a.key, 'document', t.title + a.file), 'document')}">`, `        <Url>${esc(a.file)}</Url>`, ...(a.title ? [`        <Description>${esc(a.title)}</Description>`] : []), '      </DocumentReference>');
                }
                x.push('    </DocumentReferences>');
            }
            if (t.comments.length) {
                x.push('    <Comments>');
                for (const c of t.comments) {
                    comments++;
                    if (!c.at)
                        tally.add(`A comment with no time is written with the date ${EPOCH} (BCF requires one)`, 'comments', 0, undefined, 'approximated');
                    if (!c.author)
                        tally.add('A comment with no author is written with an empty Author (BCF requires one)', 'comments', 0, undefined, 'approximated');
                    x.push(`      <Comment Guid="${unique(guidOf(c.key, 'comment', t.title + '\0' + c.text + c.at), 'comment')}">`, `        <Date>${bcfDate(c.at, EPOCH)}</Date>`, `        <Author>${esc(c.author)}</Author>`, `        <Comment>${esc(c.text)}</Comment>`, '      </Comment>');
                }
                x.push('    </Comments>');
            }
            components += t.components.length;
            viewpoints += t.viewpoints.length;
            put(`${guid}/markup.bcf`, head + `<Markup>\n  <Topic Guid="${guid}" TopicType="${esc(t.topicType)}" TopicStatus="${esc(t.status)}">\n${x.join('\n')}\n  </Topic>\n</Markup>\n`);
        }
        tally.flush(notes);
        if (result.topics.some(t => t.created || t.due || t.comments.some(c => c.at)))
            notes.approximated(0, 'SBN times have no zone. They are written as UTC (a trailing Z), a date alone as midnight (Open: owner decision)');
        if (viewpoints)
            notes.dropped(0, `${viewpoints} viewpoint${viewpoints === 1 ? '' : 's'} not written: a BCF viewpoint needs camera data SBN does not hold, so no viewpoints are written and the snapshot file names are not carried`);
        if (components)
            notes.dropped(0, `${components} referenced component${components === 1 ? '' : 's'} not written: BCF keeps components inside viewpoints, and no viewpoint is written (Open: owner decision)`);
        if (attachments)
            notes.approximated(0, `${attachments} attachment${attachments === 1 ? '' : 's'} written as document references that name the file (the Url); the supported word and the reason are not carried`);
        notes.approximated(0, 'SBN holds no GUIDs: a topic, comment or attachment whose name is a GUID keeps it, and every other gets a GUID worked out from its name and text (the same SBN gives the same package)');
        notes.dropped(0, 'SBN holds no labels, descriptions, stages, modified dates or related topics, so none is written; no extensions.xml is written');
        return { bytes: writeZip(zipItems), report: notes.list, topics: result.topics.length };
    }
    catch (error) {
        return none('The SBN could not be exported: ' + (error instanceof Error ? error.message : String(error)));
    }
}
//# sourceMappingURL=bcf.js.map