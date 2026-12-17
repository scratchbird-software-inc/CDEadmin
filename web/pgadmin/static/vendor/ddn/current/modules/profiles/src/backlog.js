/**
 * backlog.list@1 (catalogues C040 and C041): the groups, the ranks and the checks of one product backlog, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: items (objects with x_backlog size, ready, sprint, note, evidence and owner, written in priority order) and the
 * view options product_goal and sprint_goal. The only derived values are an item's rank (its position in the written order, counted from 1) and the number of
 * items in each group. Nothing is added up, no capacity or velocity is computed and nobody is assigned. The rules are in standard/codex/BACKLOG-RULES.md.
 */
export const BACKLOG_HEADING = 'Backlog';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "1 item", "3 items". */
export const backlogCount = (n) => `${n} item${n === 1 ? '' : 's'}`;
export function computeBacklog(inputs, productGoal, sprintGoal) {
    const issues = [];
    const goal = clean(productGoal);
    if (!goal)
        issues.push({ code: 'DDN-BACKLOG-GOAL', message: 'A backlog needs a product goal: set the view option product_goal', incomplete: true });
    if (!inputs.length)
        issues.push({ code: 'DDN-BACKLOG-EMPTY', message: 'The backlog has no items' });
    const items = inputs.map((n, i) => {
        const written = clean(n.ready);
        return { key: n.key, title: n.title, rank: i + 1, size: clean(n.size), ready: written === 'yes' || written === 'no' ? written : '', sprint: clean(n.sprint), note: clean(n.note), evidence: clean(n.evidence), owner: clean(n.owner) };
    });
    const firstWith = new Map();
    inputs.forEach((n, i) => {
        const written = clean(n.ready), item = items[i];
        if (written && written !== 'yes' && written !== 'no')
            issues.push({ code: 'DDN-BACKLOG-VALUE', message: 'ready is yes or no; any other word draws no mark', key: n.key });
        if (item.sprint && item.ready !== 'yes')
            issues.push({ code: 'DDN-BACKLOG-READY', message: `This item is selected into ${item.sprint} but is not marked ready`, key: n.key });
        const title = clean(n.title);
        if (title) {
            if (firstWith.has(title))
                issues.push({ code: 'DDN-BACKLOG-DUPLICATE', message: `Another item already has the title "${title}"`, key: n.key });
            else
                firstWith.set(title, n.key);
        }
    });
    const sprints = [];
    for (const item of items)
        if (item.sprint && !sprints.includes(item.sprint))
            sprints.push(item.sprint);
    const groups = sprints.map(sprint => ({ sprint, heading: sprint, items: items.filter(i => i.sprint === sprint) }));
    const rest = items.filter(i => !i.sprint);
    if (rest.length)
        groups.push({ sprint: '', heading: BACKLOG_HEADING, items: rest });
    return { productGoal: goal, sprintGoal: clean(sprintGoal), items, groups, issues };
}
//# sourceMappingURL=backlog.js.map