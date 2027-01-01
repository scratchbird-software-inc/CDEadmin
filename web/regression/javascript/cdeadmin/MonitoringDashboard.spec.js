import url_for from 'sources/url_for';
import {dashboardPage, monitoringAddress} from 'sources/cdeadmin_ui/integrations/ddn/monitoringDashboard';
jest.mock('sources/url_for', () => jest.fn());

it('keeps the path Studio is served from', () => {
  url_for.mockReturnValue('/studio/cdeadmin/api/monitoring/firebird');
  expect(monitoringAddress('mysql', 'dashboard', {serverId: 7, targetId: 'a b'})).toBe('/studio/cdeadmin/api/monitoring/mysql/dashboard?sid=7&target_id=a+b');
  url_for.mockReturnValue(undefined);
  expect(monitoringAddress('sqlite', 'definition')).toBe('/cdeadmin/api/monitoring/sqlite/definition');
});
it('shows the chosen page, or the one the dashboard opens with', () => {
  const made = {format: 'f', entry: 'e', view: 'mine', files: {}, pages: ['one', 'two'], version: 2};
  expect(dashboardPage(made, 'two')).toEqual({format: 'f', entry: 'e', view: 'two', files: {}});
  expect(dashboardPage(made, 'gone').view).toBe('mine');
  expect(dashboardPage(null)).toBeNull();
});
