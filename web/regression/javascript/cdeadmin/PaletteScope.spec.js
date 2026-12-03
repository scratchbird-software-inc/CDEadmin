import {placedTibActionIdSet} from 'sources/cdeadmin_ui/shell/ProjectShell';

describe('command palette scope', () => {
  it('lists every action on the focused module icon bar, stacked controls included', () => {
    const ids = placedTibActionIdSet({
      ribbonTabs: [{groups: [
        {actions: ['analytics.job.new', {actionId: 'analytics.display.new'}]},
        {controls: [{type: 'stack', controls: ['analytics.alerts']}, {type: 'separator'}]},
      ]}],
      quickAccess: ['shell.save'],
    });
    expect([...ids].sort()).toEqual(
      ['analytics.alerts', 'analytics.display.new', 'analytics.job.new', 'shell.save']);
  });
  it('has no scope when no module is focused', () => {
    expect(placedTibActionIdSet(null)).toBeNull();
  });
});

describe('left drawer names', () => {
  it('names the drawer for the module, not the shared project tree', () => {
    const {DRAWER_TITLE_BY_APP} = require('sources/cdeadmin_ui/shell/ProjectShell');
    expect(DRAWER_TITLE_BY_APP['erd-designer']).toBe('Design Navigator');
    expect(DRAWER_TITLE_BY_APP['cube-designer']).toBe('Design Navigator');
    expect(DRAWER_TITLE_BY_APP.analytics).toBe('Job Navigator');
  });
});

describe('surfaces hosted as Project Explorer instances', () => {
  const {hostedSurfaceDrawerTitle} = require('sources/cdeadmin_ui/shell/ProjectShell');
  it('names the drawer for the surface', () => {
    expect(hostedSurfaceDrawerTitle({appId: 'project-explorer', leftDrawerTitle: 'Design Navigator'}))
      .toBe('Design Navigator');
    expect(hostedSurfaceDrawerTitle({appId: 'project-explorer', leftDrawerTitle: 'Data Quality'}))
      .toBe('Data Quality');
  });
  it('leaves the real Project Explorer and other modules alone', () => {
    expect(hostedSurfaceDrawerTitle({appId: 'project-explorer', leftDrawerTitle: 'Project Navigator'})).toBe('');
    expect(hostedSurfaceDrawerTitle({appId: 'project-explorer'})).toBe('');
    expect(hostedSurfaceDrawerTitle({appId: 'data-navigator', leftDrawerTitle: 'Data Navigator'})).toBe('');
  });
});
