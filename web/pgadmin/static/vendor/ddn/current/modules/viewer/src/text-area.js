// Shared by the standalone shell (every mode) and the designer's live source (designer plan D3b).
/** Replaces a text area's value without moving the caret or scroll when the text is unchanged. */
export function replaceKeepingCaret(editor, text) {
    if (editor.value === text)
        return;
    const start = editor.selectionStart, end = editor.selectionEnd, scroll = editor.scrollTop, focused = editor.ownerDocument.activeElement === editor;
    editor.value = text;
    if (focused)
        editor.setSelectionRange(Math.min(start, text.length), Math.min(end, text.length));
    editor.scrollTop = scroll;
}
//# sourceMappingURL=text-area.js.map