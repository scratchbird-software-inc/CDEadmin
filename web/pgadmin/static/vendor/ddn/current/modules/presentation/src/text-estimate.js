// The fixed estimate of how wide text is (standard/presentation/rendering-labels.md, section 2). The layout does not measure text with the font:
// every program counts the same factors, so labels and boxes come out the same everywhere.
/** The width of `value` at `size`: the sum of a factor per character (outside Latin 1, M W @ # % 0.9, space i l . , ' : ; 0.4, any other 0.65) times the size. */
export function estimateText(value, size) {
    return [...value].reduce((sum, char) => sum + (/[^\u0000-ɏ]/u.test(char) ? 1 : /[MW@#%]/.test(char) ? .9 : /[il.,' :;]/.test(char) ? .4 : .65) * size, 0);
}
/** The text cut to `limit` with an ellipsis when it is wider (at least one character is kept); the text itself when it fits. */
export function fitWithEllipsis(value, size, limit) {
    if (estimateText(value, size) <= limit)
        return value;
    const chars = [...value];
    let keep = chars.length - 1;
    while (keep > 1 && estimateText(chars.slice(0, keep).join('').trimEnd() + '…', size) > limit)
        keep--;
    return chars.slice(0, Math.max(1, keep)).join('').trimEnd() + '…';
}
//# sourceMappingURL=text-estimate.js.map