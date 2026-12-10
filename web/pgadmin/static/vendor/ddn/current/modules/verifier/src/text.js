const companion = /^﻿?(?:\s*(?:\/\/.*)?\n)*\s*version\s+["']?ddn[an]-next-1/;
/** One text becomes `main.ddn`; with several files the entry is the first DDN file (not a DDNA/DDNN companion). */
export function createSourceSet(input, entry) {
    const named = typeof input === 'string' ? [['main.ddn', input]] : Object.entries(input ?? {});
    if (!named.length)
        throw Error('createSourceSet needs DDN text or at least one file');
    for (const [id, text] of named)
        if (!id || typeof text !== 'string')
            throw Error('Each file needs a name and text: ' + String(id));
    const chosen = entry ?? (named.find(([, text]) => !companion.test(text)) ?? named[0])[0];
    if (!named.some(([id]) => id === chosen))
        throw Error('The entry is not one of the files: ' + chosen);
    return { entry: chosen, files: named.map(([id, text]) => ({ id, text, revision: '1', encoding: 'utf-8', writable: true })) };
}
/** A verifyText bound to a default verifier, created on first use and then reused. */
export function verifyTextWith(defaultVerifier) {
    let cached;
    return (input, options = {}) => {
        const { verifier, ...rest } = options;
        const sources = createSourceSet(input);
        return (verifier ?? (cached ??= defaultVerifier())).verifySources(sources, { scope: { kind: 'workarea' }, level: 'review', purpose: 'design', ...rest });
    };
}
//# sourceMappingURL=text.js.map