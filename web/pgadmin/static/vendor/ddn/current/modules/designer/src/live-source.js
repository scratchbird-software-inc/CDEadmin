import { decodeSources } from '../../language/src/index.js';
export { replaceKeepingCaret } from '../../viewer/src/text-area.js';
import { replaceKeepingCaret } from '../../viewer/src/text-area.js';
import { t } from '../../viewer/src/i18n.js';
import './messages-parts-en.js';
/** The working source set: the runtime's files with one file's text replaced. */
export function withFileText(sources, file, text) {
    return { ...sources, files: sources.files.map(f => f.id === file ? { ...f, text } : f) };
}
/** Decode-only check: the diagnostics, and whether the text is free of errors. */
export function checkSource(sources) {
    const diagnostics = decodeSources(sources).diagnostics;
    return { diagnostics, valid: !diagnostics.some(d => d.severity === 'error') };
}
/**
 * Applies new text for one or more files as one edit-source command (one undo step). `current()` reports
 * whether the caller's text is still the latest; when it is not, the prepared command is discarded and the
 * result is "superseded" (the caller applies again later).
 */
export async function applySourceTexts(designer, runtime, texts, current, task) {
    const sources = runtime.sources();
    if (!sources)
        return { kind: 'unchanged' };
    const patches = sources.files.flatMap(previous => { const text = texts.get(previous.id); return text === undefined || text === previous.text ? [] : [{ file: previous.id, base: previous.revision, start: 0, end: previous.text.length, text }]; });
    if (!patches.length)
        return { kind: 'unchanged' };
    const prepared = await designer.commands.prepare({ kind: 'edit-source', patches }, task);
    if (!current()) {
        if (prepared.ok)
            designer.commands.discard(prepared.command.id);
        return { kind: 'superseded' };
    }
    if (!prepared.ok)
        return { kind: 'rejected', diagnostics: prepared.failure.diagnostics };
    const committed = await designer.commands.commit(prepared.command.id, task);
    if (!committed.ok)
        return { kind: 'rejected', diagnostics: committed.failure.diagnostics };
    return { kind: current() ? 'applied' : 'superseded' };
}
export function createLiveSource(options) {
    const { editor, designer, runtime } = options, delay = options.delay ?? 600;
    let dirty = false, conflict = false, applying = false, generation = 0, timer, destroyed = false;
    const schedule = () => { clearTimeout(timer); timer = setTimeout(() => { void validate(); }, delay); };
    const sync = () => {
        const sources = runtime.sources(), file = sources?.files.find(f => f.id === options.file());
        if (!sources || !file)
            return;
        replaceKeepingCaret(editor, file.text);
        dirty = false;
        conflict = false;
        options.onDiagnostics([]);
        options.onSynced?.(sources);
    };
    async function validate(force = false) {
        if (destroyed || !dirty || options.blocked?.())
            return;
        const sources = runtime.sources();
        if (!sources)
            return;
        const check = checkSource(withFileText(sources, options.file(), editor.value));
        options.onDiagnostics(check.diagnostics);
        if (!check.valid && !force)
            return;
        if (applying) {
            schedule();
            return;
        }
        applying = true;
        const mine = generation, text = editor.value;
        try {
            dirty = false;
            const result = await applySourceTexts(designer, runtime, new Map([[options.file(), text]]), () => mine === generation);
            if (result.kind === 'rejected') {
                dirty = true;
                options.onDiagnostics(result.diagnostics);
            }
            else if (result.kind === 'superseded') {
                dirty = true;
                schedule();
            }
        }
        catch (error) {
            dirty = true;
            options.onStatus?.(error instanceof Error ? error.message : String(error));
        }
        finally {
            applying = false;
        }
    }
    const onInput = () => { dirty = true; generation++; schedule(); };
    editor.addEventListener('input', onInput);
    const unsubscribe = runtime.subscribe(event => {
        if (event.kind !== 'revision' || destroyed)
            return;
        if (dirty && applying)
            schedule();
        else if (dirty) {
            conflict = true;
            options.onStatus?.(t('liveSource.conflict'));
        }
        else
            sync();
    });
    return {
        dirty: () => dirty, conflict: () => conflict,
        applyNow: () => validate(true),
        reload: sync,
        destroy() { destroyed = true; clearTimeout(timer); editor.removeEventListener('input', onInput); unsubscribe(); },
    };
}
//# sourceMappingURL=live-source.js.map