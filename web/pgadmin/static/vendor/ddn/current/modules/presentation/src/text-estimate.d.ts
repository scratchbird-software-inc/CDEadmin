/** The width of `value` at `size`: the sum of a factor per character (outside Latin 1, M W @ # % 0.9, space i l . , ' : ; 0.4, any other 0.65) times the size. */
export declare function estimateText(value: string, size: number): number;
/** The text cut to `limit` with an ellipsis when it is wider (at least one character is kept); the text itself when it fits. */
export declare function fitWithEllipsis(value: string, size: number, limit: number): string;
