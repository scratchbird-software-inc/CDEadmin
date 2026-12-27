import fs from 'fs';
import path from 'path';
import {resolveIconDefinition} from 'sources/cdeadmin_ui/icons/registry';

// Owner direction, 2026-12-26: every distinct action has an icon of its own. These interface actions used to borrow
// the generic settings, edit, view, close, save, statistics, attach or SQL-preview icon.
const JS = path.resolve(__dirname, '../../../pgadmin/static/js');
const read = (p) => fs.readFileSync(path.join(JS, p), 'utf8');

const NEW = ['column_settings', 'display_format', 'blob_editor', 'spatial_inspector', 'font_alignment', 'rename_tab',
  'value_inspector', 'interface_designer', 'appearance', 'customize_bar', 'drawer_right', 'set_parent', 'attach_tab',
  'clear_filters', 'hide_column', 'remove_row', 'save_layout', 'metrics_plan', 'generate_sql', 'copy_tsv',
  'staged_sql'];

describe('interface action icons', () => {
  it('registers a component icon for each new action', () => {
    NEW.forEach((n) => {
      const def = resolveIconDefinition(`action.${n}`);
      expect(def.key).toBe(`action.${n}`);
      expect(def.kind).toBe('component');
    });
  });

  it('draws each one differently from the others', () => {
    const src = read('cdeadmin_ui/icons/registry.js');
    const bodies = NEW.map((n) => {
      const name = new RegExp(`\\n  ${n}: (\\w+),`).exec(src)[1];
      return new RegExp(`function ${name}\\(props\\)[\\s\\S]*?</svg>`).exec(src)[0].replace(/\s+/g, ' ');
    });
    expect(new Set(bodies).size).toBe(NEW.length);
  });

  it('uses them where the actions are', () => {
    const data = read('cdeadmin_ui/surfaces/DataEditSurface.jsx');
    ['column_settings', 'display_format', 'blob_editor', 'spatial_inspector', 'font_alignment', 'value_inspector',
      'clear_filters', 'hide_column', 'save_layout', 'metrics_plan', 'copy_tsv', 'staged_sql', 'generate_sql']
      .forEach((n) => expect(data).toContain(`action.${n}'`));
    expect(read('cdeadmin_ui/platform/bootstrap.js')).toEqual(expect.stringContaining('action.interface_designer'));
    expect(read('cdeadmin_ui/shell/ProjectShell.jsx')).toEqual(expect.stringContaining('action.rename_tab'));
    expect(read('cdeadmin_ui/projects/ProjectExplorer.jsx')).toEqual(expect.stringContaining('action.set_parent'));
  });
});
