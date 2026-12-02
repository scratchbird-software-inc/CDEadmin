/*
 * The acceptance corpus of docs/ANALYTICS_MODULE.md SQ-23 through the form (SQ-15): each model is read into the builder's
 * draft and written back, and must come out the same. A model the form cannot edit says so (UnsupportedInForm); the list of
 * those is fixed here, so a new gap shows up as a failure rather than as a silently dropped clause.
 * The fixture is written from tools/tests/sql_corpus.py (tools/tests/test_query_builder_cases.py checks it is current).
 */
import corpus from './fixtures/queryCorpus.json';
import {UnsupportedInForm, fromModel, toModel} from '../../../pgadmin/static/js/cdeadmin_ui/editors/sqlBuilderModel';

/* The form writes the defaults the corpus leaves out (ascending order, no set operators); both mean the same. */
function canonical(node) {
  if(Array.isArray(node)) return node.map(canonical);
  if(node && typeof node === 'object') {
    const out = {};
    Object.entries(node).forEach(([key, value]) => {
      if(key === 'operators' && Array.isArray(value) && value.length === 0) return;
      if(key === 'direction' && value === 'asc') return;
      if(key === 'param' && value && value.type === 'text') { out[key] = {name: value.name}; return; }
      out[key] = canonical(value);
    });
    return out;
  }
  return node;
}

// What the form does not edit yet, by corpus entry, and why.
const NOT_EDITED = {
  derived_table: 'a derived table in FROM',
  cte_inside_derived_table: 'a derived table in FROM',
  scalar_subquery: 'a scalar subquery',
  exists_filter: 'EXISTS',
  in_subquery: 'IN (subquery)',
  group_by_expression: 'GROUP BY an expression (the form groups by columns)',
};

describe('the query builder reads and writes the SQ-23 corpus', () => {
  it.each(corpus.map((entry) => [entry.name, entry.model]))('%s', (name, model) => {
    let draft;
    try {
      draft = fromModel(model);
    } catch(error) {
      if(error instanceof UnsupportedInForm) {
        expect(Object.keys(NOT_EDITED)).toContain(name);
        return;
      }
      throw error;
    }
    expect(Object.keys(NOT_EDITED)).not.toContain(name);
    expect(canonical(toModel(draft))).toEqual(canonical(model));
  });
});
