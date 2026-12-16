/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The PostgreSQL ``EXPLAIN (FORMAT JSON)`` plan as the shared plan graph (the shape ``parseMySQLPlan`` returns:
 * {available, format, nodes[{id, label, path, parent, children, facts[{name, value}], actual}], roots, metadata, hasActual}).
 * Presentation only: this never runs or rewrites SQL.
 */

import {PLAN_LIMITS} from '../../Dialogs/mysqlPlanPresentation';

const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const text = (value) => (typeof value === 'string' ? value : JSON.stringify(value));
const num = (value) => (typeof value === 'number' && Number.isFinite(value) ? value : null);

function label(plan) {
  let out = String(plan['Node Type'] || 'Node');
  if (plan['Strategy']) out += ` (${plan['Strategy']})`;
  if (plan['Index Name']) out += ` using ${plan['Index Name']}`;
  if (plan['Relation Name']) out += ` on ${plan['Schema'] ? plan['Schema'] + '.' : ''}${plan['Relation Name']}`;
  else if (plan['CTE Name']) out += ` on ${plan['CTE Name']}`;
  if (plan['Alias'] && plan['Alias'] !== plan['Relation Name']) out += ` ${plan['Alias']}`;
  return out;
}

/** Inclusive time of a node over all its loops, in milliseconds (null when the plan was not run). */
function inclusive(plan) {
  const total = num(plan['Actual Total Time']);
  if (total === null) return null;
  return total * (num(plan['Actual Loops']) ?? 1);
}

export function parsePostgresPlan(source) {
  if (typeof source !== 'string' || !source.trim()) return {available: false, reason: 'No plan text was returned.'};
  if (new TextEncoder().encode(source).length > PLAN_LIMITS.bytes) {
    return {available: false, reason: 'The plan exceeds the 4 MiB graphical limit.'};
  }
  let parsed;
  try {
    parsed = JSON.parse(source);
  } catch {
    return {available: false, reason: 'The plan is not JSON, so it is shown as text.'};
  }
  const root = Array.isArray(parsed) ? parsed[0] : parsed;
  if (!isObject(root) || !isObject(root.Plan)) return {available: false, reason: 'The JSON is not a PostgreSQL plan.'};
  const nodes = [];
  try {
    const add = (plan, parent, path, depth) => {
      if (depth > PLAN_LIMITS.depth || nodes.length >= PLAN_LIMITS.nodes) {
        throw new RangeError('The plan exceeds the graphical node or nesting limit.');
      }
      const node = {id: nodes.length, label: label(plan), path, parent, children: [], facts: [],
        actual: plan['Actual Total Time'] !== undefined};
      nodes.push(node);
      if (parent !== null) nodes[parent].children.push(node.id);
      const kids = Array.isArray(plan.Plans) ? plan.Plans.filter(isObject) : [];
      for (const [key, value] of Object.entries(plan)) {
        if (key !== 'Plans' && key !== 'Node Type') node.facts.push({name: key, value: text(value)});
      }
      const own = inclusive(plan);
      if (own !== null) {
        const below = kids.reduce((sum, kid) => sum + (inclusive(kid) ?? 0), 0);
        node.facts.push({name: 'Exclusive Time (ms, all loops)', value: String(Math.max(0, +(own - below).toFixed(3)))});
      }
      kids.forEach((kid, index) => add(kid, node.id, `${path}.Plans[${index}]`, depth + 1));
    };
    add(root.Plan, null, '$[0].Plan', 0);
  } catch (error) {
    return {available: false, reason: error.message};
  }
  return {
    available: true, format: 'JSON', nodes, roots: [0], hasActual: nodes.some((n) => n.actual),
    metadata: Object.entries(root).filter(([key]) => key !== 'Plan').map(([name, value]) => ({name, value: text(value)})),
  };
}

/** The slowest nodes by exclusive time, for the plan's Analysis list. */
export function slowestNodes(graph, limit = 3) {
  const timed = (graph.nodes || []).map((node) => {
    const fact = node.facts.find((f) => f.name.startsWith('Exclusive Time'));
    return fact ? {node, ms: Number(fact.value)} : null;
  }).filter(Boolean);
  return timed.sort((a, b) => b.ms - a.ms).slice(0, limit).filter((t) => t.ms > 0);
}
