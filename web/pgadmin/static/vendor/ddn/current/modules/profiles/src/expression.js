/**
 * A small, safe arithmetic language shared by the modelling profiles (stock and flow, scenario calculations).
 * Numbers, symbols, `+ - * / ^`, unary minus, parentheses and the functions min max abs sqrt exp ln floor ceil round pow.
 * It is a hand-written recursive-descent parser and a tree-walking evaluator: no eval, no Function, no host access.
 * Precedence, loosest first: `+ -` (left), `* /` (left), unary `-`, `^` (right). So `2^3^2` is 512 and `-2^2` is -4;
 * the exponent may carry its own sign (`2^-1` is 0.5). `+` is not a unary sign. Limits: 500 characters, nesting depth 64
 * (each open parenthesis or call, each unary minus and each `^` counts one). A result that is not a finite number is an error, never a value.
 * `round` rounds a half away from zero. Positions are 0-based character indexes into the text.
 */
export const EXPRESSION_MAX_LENGTH = 500, EXPRESSION_MAX_DEPTH = 64;
/** Allowed argument counts per function: [fewest, most]. */
export const EXPRESSION_FUNCTIONS = Object.freeze({
    min: [2, 64], max: [2, 64], abs: [1, 1], sqrt: [1, 1], exp: [1, 1], ln: [1, 1], floor: [1, 1], ceil: [1, 1], round: [1, 1], pow: [2, 2],
});
const isFunction = (name) => Object.prototype.hasOwnProperty.call(EXPRESSION_FUNCTIONS, name);
class Stop {
    error;
    constructor(error) {
        this.error = error;
    }
}
/** Parse text into a tree, or the first error with its position. */
export function parseExpression(text) {
    const fail = (code, message, position) => { throw new Stop({ code, message, position }); };
    if (text.length > EXPRESSION_MAX_LENGTH)
        return { ok: false, error: { code: 'too-long', message: `The expression is longer than ${EXPRESSION_MAX_LENGTH} characters.`, position: EXPRESSION_MAX_LENGTH } };
    let i = 0, depth = 0;
    const skip = () => { while (i < text.length && ' \t\r\n'.includes(text[i]))
        i++; };
    const peek = () => { skip(); return i < text.length ? text[i] : ''; };
    const deeper = () => { if (++depth > EXPRESSION_MAX_DEPTH)
        fail('too-deep', `The expression is nested deeper than ${EXPRESSION_MAX_DEPTH}.`, i); };
    const digit = (c) => c !== undefined && c >= '0' && c <= '9';
    const word = (c, first) => c !== undefined && c !== '' && ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c === '_' || (!first && digit(c)));
    const stray = (c) => /[A-Za-z0-9_.+\-*/^(),]/.test(c) ? fail('unexpected', `Unexpected ${c}.`, i) : fail('bad-character', `The character ${c} is not allowed.`, i);
    function number() {
        const start = i;
        while (digit(text[i]))
            i++;
        if (text[i] === '.') {
            i++;
            while (digit(text[i]))
                i++;
        }
        if (i - start === 1 && text[start] === '.')
            fail('bad-number', 'A number needs digits.', start);
        if (text[i] === 'e' || text[i] === 'E') {
            const e = i;
            i++;
            if (text[i] === '+' || text[i] === '-')
                i++;
            if (!digit(text[i]))
                fail('bad-number', 'An exponent needs digits.', e);
            while (digit(text[i]))
                i++;
        }
        if (word(text[i], true))
            fail('bad-number', 'A number cannot run into a name.', start);
        const value = Number(text.slice(start, i));
        if (!Number.isFinite(value))
            fail('bad-number', 'The number is too large.', start);
        return { kind: 'num', value };
    }
    function primary() {
        const c = peek(), at = i;
        if (c === '')
            return fail('unexpected', 'The expression ends where a value was expected.', i);
        if (digit(c) || c === '.')
            return number();
        if (word(c, true)) {
            while (word(text[i], false))
                i++;
            const name = text.slice(at, i);
            if (peek() !== '(')
                return { kind: 'sym', name };
            if (!isFunction(name))
                fail('unknown-function', `${name} is not a function.`, at);
            i++;
            deeper();
            const args = [];
            if (peek() === ')')
                fail('arity', `${name} needs arguments.`, at);
            for (;;) {
                args.push(expr());
                const d = peek();
                if (d === ',') {
                    i++;
                    continue;
                }
                if (d === ')') {
                    i++;
                    break;
                }
                return d === '' ? fail('unclosed', 'A parenthesis is not closed.', at) : stray(d);
            }
            depth--;
            const [lo, hi] = EXPRESSION_FUNCTIONS[name];
            if (args.length < lo || args.length > hi)
                fail('arity', lo === hi ? `${name} takes ${lo} argument${lo === 1 ? '' : 's'}, not ${args.length}.` : `${name} takes ${lo} to ${hi} arguments, not ${args.length}.`, at);
            return { kind: 'call', name, args };
        }
        if (c === '(') {
            i++;
            deeper();
            const inner = expr();
            const d = peek();
            if (d !== ')')
                return d === '' ? fail('unclosed', 'A parenthesis is not closed.', at) : stray(d);
            i++;
            depth--;
            return inner;
        }
        return stray(c);
    }
    function unary() {
        if (peek() === '-') {
            i++;
            deeper();
            const arg = unary();
            depth--;
            return { kind: 'neg', arg };
        }
        const left = primary();
        if (peek() !== '^')
            return left;
        i++;
        deeper();
        const right = unary();
        depth--;
        return { kind: 'bin', op: '^', left, right };
    }
    function chain(next, ops) {
        let left = next();
        for (let c = peek(); c !== '' && ops.includes(c); c = peek()) {
            i++;
            left = { kind: 'bin', op: c, left, right: next() };
        }
        return left;
    }
    const term = () => chain(unary, '*/');
    function expr() { return chain(term, '+-'); }
    try {
        if (peek() === '')
            return { ok: false, error: { code: 'empty', message: 'The expression is empty.', position: 0 } };
        const ast = expr();
        const c = peek();
        if (c !== '')
            return stray(c);
        return { ok: true, ast };
    }
    catch (e) {
        if (e instanceof Stop)
            return { ok: false, error: e.error };
        throw e;
    }
}
/** Evaluate a tree. Symbols come from env; a result that is not finite is an error. */
export function evaluate(ast, env = {}) {
    const lookup = (name) => env instanceof Map ? env.get(name) : Object.prototype.hasOwnProperty.call(env, name) ? env[name] : undefined;
    const bad = (code, message, symbol) => { throw { code, message, ...(symbol === undefined ? {} : { symbol }) }; };
    const fin = (x) => Number.isFinite(x) ? (x === 0 ? 0 : x) : bad('not-finite', 'The result is not a finite number.');
    function go(n) {
        switch (n.kind) {
            case 'num': return n.value;
            case 'sym': {
                const v = lookup(n.name);
                return typeof v === 'number' ? fin(v) : bad('unbound', `${n.name} has no value.`, n.name);
            }
            case 'neg': return fin(-go(n.arg));
            case 'bin': {
                const a = go(n.left), b = go(n.right);
                switch (n.op) {
                    case '+': return fin(a + b);
                    case '-': return fin(a - b);
                    case '*': return fin(a * b);
                    case '/': return b === 0 ? bad('divide-by-zero', 'Division by zero.') : fin(a / b);
                    default: return power(a, b);
                }
            }
            default: {
                const v = n.args.map(go), a = v[0];
                switch (n.name) {
                    case 'min': return Math.min(...v);
                    case 'max': return Math.max(...v);
                    case 'abs': return Math.abs(a);
                    case 'sqrt': return a < 0 ? bad('sqrt-domain', 'The square root of a negative number.') : fin(Math.sqrt(a));
                    case 'exp': return fin(Math.exp(a));
                    case 'ln': return a <= 0 ? bad('ln-domain', 'The logarithm of a number that is not positive.') : fin(Math.log(a));
                    case 'floor': return fin(Math.floor(a));
                    case 'ceil': return fin(Math.ceil(a));
                    case 'round': return fin(a < 0 ? -Math.round(-a) : Math.round(a));
                    default: return power(a, v[1]);
                }
            }
        }
    }
    const power = (a, b) => a === 0 && b < 0 ? bad('divide-by-zero', 'Zero to a negative power.') : fin(Math.pow(a, b));
    try {
        return { ok: true, value: go(ast) };
    }
    catch (e) {
        if (e !== null && typeof e === 'object' && 'code' in e && 'message' in e)
            return { ok: false, error: e };
        throw e;
    }
}
/** The symbols an expression reads, each once, in the order they first appear. Function names are not symbols. */
export function freeSymbols(ast) {
    const seen = new Set();
    const go = (n) => {
        if (n.kind === 'sym')
            seen.add(n.name);
        else if (n.kind === 'neg')
            go(n.arg);
        else if (n.kind === 'bin') {
            go(n.left);
            go(n.right);
        }
        else if (n.kind === 'call')
            n.args.forEach(go);
    };
    go(ast);
    return [...seen];
}
/**
 * Order named definitions so each comes after the definitions it reads (symbols that are not defined are inputs and are ignored).
 * Deterministic: depth-first in the order given, reading each definition's symbols in the order they appear.
 * A cycle is returned as the names along it, closed by repeating the first (a reads itself: ['a','a']; a reads b reads a: ['a','b','a']).
 */
export function dependencyOrder(definitions) {
    const defs = new Map(definitions), order = [], state = new Map(), path = [];
    function visit(name) {
        state.set(name, 1);
        path.push(name);
        for (const s of freeSymbols(defs.get(name))) {
            if (!defs.has(s))
                continue;
            if (state.get(s) === 1)
                return [...path.slice(path.indexOf(s)), s];
            if (!state.has(s)) {
                const c = visit(s);
                if (c)
                    return c;
            }
        }
        path.pop();
        state.set(name, 2);
        order.push(name);
        return undefined;
    }
    for (const name of defs.keys())
        if (!state.has(name)) {
            const c = visit(name);
            if (c)
                return { ok: false, cycle: c };
        }
    return { ok: true, order };
}
/** A number as text: 6 significant digits, trailing zeros dropped, a plain minus sign, no exponent from 1e-6 up to (not including) 1e15, never -0. Not finite gives '?'. */
export function formatNumber(x) {
    if (!Number.isFinite(x))
        return '?';
    if (x === 0)
        return '0';
    const [m, e] = Math.abs(x).toExponential(5).split('e');
    const exp = Number(e), digits = m.replace('.', '').replace(/0+$/, ''), sign = x < 0 ? '-' : '';
    if (exp < -6 || exp >= 15)
        return `${sign}${digits[0]}${digits.length > 1 ? '.' + digits.slice(1) : ''}e${exp < 0 ? '-' : '+'}${Math.abs(exp)}`;
    if (exp < 0)
        return `${sign}0.${'0'.repeat(-exp - 1)}${digits}`;
    return sign + (digits.length <= exp + 1 ? digits + '0'.repeat(exp + 1 - digits.length) : `${digits.slice(0, exp + 1)}.${digits.slice(exp + 1)}`);
}
//# sourceMappingURL=expression.js.map