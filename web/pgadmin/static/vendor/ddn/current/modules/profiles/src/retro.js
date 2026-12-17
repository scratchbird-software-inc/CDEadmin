/**
 * retro.board@1 (catalogue C044): the columns, the counts and the checks of one retrospective board, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_retro kind, note, author, owner, due, status and followup), links (assoc connectors
 * written from a contribution to a prompt or a theme, or from a theme to an action) and the view option sprint. The only derived values are the number of
 * entries in each column and the caption "p prompts, c contributions, t themes, a actions (d done)". Nothing is computed from sprint or due (they are text
 * shown as written), an author called anonymous is only labelled so, and the board never claims anything about the team's psychological safety, a mood or
 * who took part: it records what the team wrote down. The rules are in standard/codex/RETRO-RULES.md.
 */
export const RETRO_KINDS = ['prompt', 'contribution', 'theme', 'action'];
export const RETRO_STATUSES = ['open', 'done', 'dropped'];
export const RETRO_HEADINGS = { prompt: 'Prompts', contribution: 'Contributions', theme: 'Themes', action: 'Actions', unsorted: 'Unsorted' };
/** The three pairs of kinds a link may join, written from the first to the second. */
export const RETRO_LINKS = [['contribution', 'prompt'], ['contribution', 'theme'], ['theme', 'action']];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "1 entry", "3 entries". */
export const retroCount = (n) => n === 1 ? '1 entry' : `${n} entries`;
/** "2 prompts, 6 contributions, 3 themes, 2 actions (1 done)" ("1 prompt", "1 contribution", "1 theme", "1 action" when the number is 1). */
export const retroCaption = (prompts, contributions, themes, actions, done) => `${prompts} prompt${prompts === 1 ? '' : 's'}, ${contributions} contribution${contributions === 1 ? '' : 's'}, ${themes} theme${themes === 1 ? '' : 's'}, ${actions} action${actions === 1 ? '' : 's'} (${done} done)`;
export function computeRetro(inputs, links, sprint) {
    const issues = [];
    const entries = inputs.map(n => {
        const k = clean(n.kind), kind = RETRO_KINDS.includes(k) ? k : '', s = clean(n.status), action = kind === 'action';
        return {
            key: n.key, title: n.title, kind, note: clean(n.note), author: kind === 'contribution' ? clean(n.author) : '',
            owner: action ? clean(n.owner) : '', due: action ? clean(n.due) : '', followup: action ? clean(n.followup) : '',
            status: action && RETRO_STATUSES.includes(s) ? s : ''
        };
    });
    const byKey = new Map(entries.map(e => [e.key, e]));
    inputs.forEach((n, i) => {
        const written = clean(n.kind), e = entries[i], status = clean(n.status);
        if (!written)
            issues.push({ code: 'DDN-RETRO-KIND', message: 'This entry has no kind: set x_retro.kind to prompt, contribution, theme or action', key: n.key, incomplete: true });
        else if (!e.kind)
            issues.push({ code: 'DDN-RETRO-KIND', message: `kind is prompt, contribution, theme or action, and "${written}" is none of them`, key: n.key, error: true });
        if (status) {
            if (e.kind && e.kind !== 'action')
                issues.push({ code: 'DDN-RETRO-STATUS', message: 'A status is read on an action only', key: n.key });
            else if (!RETRO_STATUSES.includes(status))
                issues.push({ code: 'DDN-RETRO-STATUS', message: 'status is open, done or dropped; any other word is not drawn', key: n.key });
        }
    });
    // A link is written from a contribution to the prompt it answers or the theme it was grouped into, or from a theme to the action it led to. A repeated link is checked once.
    const seen = new Set(), grouped = new Set();
    for (const link of links) {
        const a = byKey.get(link.from), z = byKey.get(link.to), id = link.from + '\0' + link.to;
        if (!a || !z || seen.has(id))
            continue;
        seen.add(id);
        if (RETRO_LINKS.some(([from, to]) => a.kind === from && z.kind === to)) {
            if (z.kind === 'theme')
                grouped.add(z.key);
            continue;
        }
        issues.push({ code: 'DDN-RETRO-LINK', message: 'A link goes from a contribution to a prompt, from a contribution to a theme or from a theme to an action, and this one joins another pair', key: link.from, error: true });
    }
    for (const e of entries) {
        if (e.kind === 'theme' && !grouped.has(e.key))
            issues.push({ code: 'DDN-RETRO-THEME', message: 'Theme with no contributions: link contributions to this theme', key: e.key });
        if (e.kind === 'action' && e.status === 'open' && !e.owner)
            issues.push({ code: 'DDN-RETRO-OWNER', message: 'Open action with no owner: set x_retro.owner', key: e.key });
        if (e.kind === 'action' && e.status === 'done' && !e.followup)
            issues.push({ code: 'DDN-RETRO-FOLLOWUP', message: 'Action claimed done without a recorded follow-up: set x_retro.followup', key: e.key });
    }
    const columns = RETRO_KINDS.map(kind => ({ kind, heading: RETRO_HEADINGS[kind], entries: entries.filter(e => e.kind === kind) }));
    const unsorted = entries.filter(e => !e.kind);
    if (unsorted.length)
        columns.push({ kind: '', heading: RETRO_HEADINGS.unsorted, entries: unsorted });
    const count = (kind) => entries.filter(e => e.kind === kind).length;
    return { sprint: clean(sprint), entries, columns, prompts: count('prompt'), contributions: count('contribution'), themes: count('theme'), actions: count('action'), done: entries.filter(e => e.kind === 'action' && e.status === 'done').length, issues };
}
//# sourceMappingURL=retro.js.map