import cases from './fixtures/queryExprCases.json';
import {
  ExprError, UnsupportedInForm, emptyCondition, fromCondition, fromExpr, emptyExpr, emptyWindowCall, exprText, hasWindow, neededOptions, toCondition, toExpr,
} from '../../../pgadmin/static/js/cdeadmin_ui/editors/queryExpr';

describe('query builder expressions', () => {
  it.each(cases.expressions)('writes $name', ({draft, model, needs}) => {
    expect(toExpr(draft)).toEqual(model);
    expect([...neededOptions(draft)].sort()).toEqual([...needs].sort());
  });

  it.each(cases.conditions)('writes the condition $name', ({draft, model, needs}) => {
    expect(toCondition(draft, 'Condition')).toEqual(model);
    expect([...neededOptions(draft)].sort()).toEqual([...needs].sort());
  });

  it('says what is missing instead of writing a half-made expression', () => {
    expect(() => toExpr(emptyExpr('column'), 'Column 1')).toThrow(/Column 1: choose a column/);
    expect(() => toExpr({...emptyExpr('aggregate'), star: false}, 'Total')).toThrow(/choose the argument of count/);
    expect(() => toExpr({...emptyWindowCall('ntile'), n: ''}, 'Bucket')).toThrow(ExprError);
    const frame = {unit: 'rows', start: {kind: 'preceding', n: 'x'}, end: null, exclude: ''};
    expect(() => toExpr({...emptyWindowCall('sum'), arg: {kind: 'column', column: '["a"]'}, frame}, 'W'))
      .toThrow(/frame start distance must be a whole number/);
  });

  it('writes a simple case on an operand and an empty group as no condition', () => {
    const node = {...emptyExpr('case'), operand: {kind: 'column', column: '["a"]'},
      whens: [{when: {kind: 'value', type: 'number', value: '1'}, then: {kind: 'value', type: 'text', value: 'one'}}]};
    expect(toExpr(node)).toEqual({case: {operand: {column: ['a']}, whens: [{when: {value: 1}, then: {value: 'one'}}]}});
    expect(toCondition({kind: 'group', combine: 'all', negate: false, items: []})).toBeUndefined();
  });

  it('finds a window anywhere in an expression and reads it back as text', () => {
    const inner = {...emptyWindowCall('rank')};
    expect(hasWindow({kind: 'binary', op: '+', left: inner, right: emptyExpr('value')})).toBe(true);
    expect(hasWindow(emptyCondition('compare'))).toBe(false);
    expect(exprText({kind: 'binary', op: '+', left: {kind: 'column', column: '["t","a"]'},
      right: {kind: 'value', type: 'number', value: '1'}})).toBe('(t.a + 1)');
  });

  it.each(cases.expressions)('reads $name back from its model and writes the same model', ({model}) => {
    expect(toExpr(fromExpr(model))).toEqual(model);
  });

  it.each(cases.conditions)('reads the condition $name back from its model', ({model}) => {
    expect(toCondition(fromCondition(model))).toEqual(model);
  });

  it('says what the form does not edit instead of dropping it', () => {
    expect(() => fromExpr({subquery: {query: {selects: []}}})).toThrow(UnsupportedInForm);
    expect(() => fromExpr({cast: {expr: {column: ['a']}, type: {numeric: [10, 2]}}})).toThrow(/precision/);
    expect(() => fromCondition({exists: {}})).toThrow(/exists is not edited/);
  });
});
