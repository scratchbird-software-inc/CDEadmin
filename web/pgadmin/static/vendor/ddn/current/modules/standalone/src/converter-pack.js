/** Convert Mermaid text to DDN with the converter pack. Resolves with an explanation, never an error, when the pack is missing. */
export async function fromMermaid(text) {
    const pack = await globalThis.DDN_LOAD_CONVERTER?.().catch(() => undefined);
    if (!pack)
        return { ddn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: 'The converter pack (ddn-convert.js) was not found beside this page, so nothing was converted.' }] };
    return pack.fromMermaid(text);
}
//# sourceMappingURL=converter-pack.js.map