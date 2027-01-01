/*
 * The plan's four views, as written by work_store/plan_ddn.py (tools/tests/test_work_planning.py keeps these files equal to its output), drawn by the vendored SBN viewer: the
 * check that SBN really shows what Planning needs. What the viewer cannot draw is a gap to report to the owner, not something to work round here.
 */
import fs from 'fs';
import path from 'path';
import {setupDDNDOM, createTestWorkspace} from './ddnTestRuntime';

const dir = path.join(__dirname, 'fixtures', 'plan_views');
const VIEWS = {gantt: 'plan', roadmap: 'roadmap', calendar: 'calendar', resources: 'load', roadmap_lanes: 'roadmap_lanes'};

describe('the plan views in the SBN viewer', () => {
  beforeAll(setupDDNDOM);
  it.each(Object.keys(VIEWS))('draws %s without an error and with what the plan holds', async (name) => {
    const text = fs.readFileSync(path.join(dir, `${name}.sbnd`), 'utf8');
    const workspace = await createTestWorkspace({[`${name}.sbnd`]: text});
    try {
      const result = await workspace.render({entry: `${name}.sbnd`, view: VIEWS[name]});
      expect(result.svg).toContain('<svg');
      expect(result.diagnostics.filter((d) => d.severity === 'error')).toEqual([]);
      const svg = result.svg;
      if (name === 'gantt') { expect(svg).toContain('Define metrics'); expect(svg).toContain('Build charts'); expect(svg).toContain('Database upgrade'); }
      if (name === 'roadmap') { expect(svg).toContain('Kick-off'); expect(svg).toContain('1.0'); expect(svg).toContain('Database upgrade'); }
      if (name === 'roadmap_lanes') {
        expect(svg).toContain('Releases'); expect(svg).toContain('Milestones'); expect(svg).toContain('Kick-off'); expect(svg).toContain('Database upgrade');
        if (process.env.PLAN_SVG_OUT) fs.writeFileSync(path.join(process.env.PLAN_SVG_OUT, 'roadmap_lanes.svg'), svg);
      }
      if (name === 'resources') { expect(svg).toContain('Ann'); expect(svg).toContain('Build charts'); }
      expect(svg.length).toBeGreaterThan(1500);
    } finally {
      workspace.destroy();
    }
  });
});
