/**
 * A small, safe arithmetic language shared by the modelling profiles (stock and flow, scenario calculations).
 * Numbers, symbols, `+ - * / ^`, unary minus, parentheses and the functions min max abs sqrt exp ln floor ceil round pow.
 * It is a hand-written recursive-descent parser and a tree-walking evaluator: no eval, no Function, no host access.
 * Precedence, loosest first: `+ -` (left), `* /` (left), unary `-`, `^` (right). So `2^3^2` is 512 and `-2^2` is -4;
 * the exponent may carry its own sign (`2^-1` is 0.5). `+` is not a unary sign. Limits: 500 characters, nesting depth 64
 * (each open parenthesis or call, each unary minus and each `^` counts one). A result that is not a finite number is an error, never a value.
 * `round` rounds a half away from zero. Positions are 0-based character indexes into the text.
 */
export declare const EXPRESSION_MAX_LENGTH = 500, EXPRESSION_MAX_DEPTH = 64;
export type ExprNode = {
    readonly kind: 'num';
    readonly value: number;
} | {
    readonly kind: 'sym';
    readonly name: string;
} | {
    readonly kind: 'neg';
    readonly arg: ExprNode;
} | {
    readonly kind: 'bin';
    readonly op: '+' | '-' | '*' | '/' | '^';
    readonly left: ExprNode;
    readonly right: ExprNode;
} | {
    readonly kind: 'call';
    readonly name: string;
    readonly args: readonly ExprNode[];
};
export type ExprParseCode = 'empty' | 'too-long' | 'too-deep' | 'bad-character' | 'bad-number' | 'unexpected' | 'unclosed' | 'unknown-function' | 'arity';
export interface ExprParseError {
    readonly code: ExprParseCode;
    readonly message: string;
    readonly position: number;
}
export type ExprParseResult = {
    readonly ok: true;
    readonly ast: ExprNode;
} | {
    readonly ok: false;
    readonly error: ExprParseError;
};
export type ExprEvalCode = 'unbound' | 'divide-by-zero' | 'ln-domain' | 'sqrt-domain' | 'not-finite';
export interface ExprEvalError {
    readonly code: ExprEvalCode;
    readonly message: string;
    readonly symbol?: string;
}
export type ExprEvalResult = {
    readonly ok: true;
    readonly value: number;
} | {
    readonly ok: false;
    readonly error: ExprEvalError;
};
export type ExprEnv = Readonly<Record<string, number>> | ReadonlyMap<string, number>;
export type ExprOrderResult = {
    readonly ok: true;
    readonly order: readonly string[];
} | {
    readonly ok: false;
    readonly cycle: readonly string[];
};
/** Allowed argument counts per function: [fewest, most]. */
export declare const EXPRESSION_FUNCTIONS: Readonly<Record<string, readonly [number, number]>>;
/** Parse text into a tree, or the first error with its position. */
export declare function parseExpression(text: string): ExprParseResult;
/** Evaluate a tree. Symbols come from env; a result that is not finite is an error. */
export declare function evaluate(ast: ExprNode, env?: ExprEnv): ExprEvalResult;
/** The symbols an expression reads, each once, in the order they first appear. Function names are not symbols. */
export declare function freeSymbols(ast: ExprNode): string[];
/**
 * Order named definitions so each comes after the definitions it reads (symbols that are not defined are inputs and are ignored).
 * Deterministic: depth-first in the order given, reading each definition's symbols in the order they appear.
 * A cycle is returned as the names along it, closed by repeating the first (a reads itself: ['a','a']; a reads b reads a: ['a','b','a']).
 */
export declare function dependencyOrder(definitions: Iterable<readonly [string, ExprNode]>): ExprOrderResult;
/** A number as text: 6 significant digits, trailing zeros dropped, a plain minus sign, no exponent from 1e-6 up to (not including) 1e15, never -0. Not finite gives '?'. */
export declare function formatNumber(x: number): string;
