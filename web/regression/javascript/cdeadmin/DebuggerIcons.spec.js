import fs from 'fs';
import path from 'path';
import {resolveIconDefinition} from 'sources/cdeadmin_ui/icons/registry';

// Every debugger toolbar button has an icon of its own (owner direction, 2026-12-26: dedicated icons for all actions,
// including the debugger elements), not one borrowed from another action such as "next row" or "delete".
const SOURCE = fs.readFileSync(
  path.resolve(__dirname, '../../../pgadmin/tools/debugger/static/js/components/ToolBar.jsx'), 'utf8');

const keys = [...SOURCE.matchAll(/icon: '(action\.[a-z_]+)'/g)].map((m) => m[1]);

describe('debugger toolbar icons', () => {
  it('finds the 13 toolbar icons in the toolbar source', () => {
    // start, step into, step over, stop, toggle and clear breakpoints, five panels, reset layout, help
    expect(keys).toHaveLength(13);
  });

  it('gives every button a registered, dedicated icon, except the shared Help icon', () => {
    const own = keys.filter((k) => k !== 'action.help');
    expect(new Set(own).size).toBe(own.length);
    own.forEach((k) => {
      const def = resolveIconDefinition(k);
      expect(def.key).toBe(k);
      expect(def.kind).toBe('component');
    });
  });

  it('does not borrow the icon of an unrelated action', () => {
    const borrowed = ['nav_next_row', 'nav_next_page', 'pin', 'delete', 'refresh', 'play', 'stop', 'layers',
      'browse_data', 'section_columns', 'section_indexes', 'section_comments'].map((n) => `action.${n}`);
    keys.forEach((k) => expect(borrowed).not.toContain(k));
  });
});
