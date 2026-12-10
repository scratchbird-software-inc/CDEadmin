/** Catalogue labels are independent of chooser drawings and controls. */
import { quoteText } from '../../language/src/index.js';
import { knownProfile } from '../../profiles/src/core.js';
// Display names come from the codex (profile contracts' label, item 1.15).
export const profileLabel = (id) => knownProfile(id)?.label ?? id;
export function profileDisplayName(id) { return `${profileLabel(id)} (${id})`; }
export function diagramHeader(name, profile, title) {
    const header = profile === 'ddn@1' ? 'erd ' + quoteText(name)
        : profile === 'mindmap.basic@1' ? 'mindmap ' + quoteText(name)
            : 'view ' + quoteText(name) + ' as ' + quoteText(profile);
    return header + (title === undefined ? '' : ' : ' + quoteText(title));
}
//# sourceMappingURL=view-labels.js.map