import choices from '../../../../tools/tests/fixtures/figures/choices.json';
import {
  FIREBIRD_ACTIVITY, FIREBIRD_TREND_METRICS, MYSQL_TREND_METRICS, POSTGRESQL_TREND_METRICS, RANK_FIELDS, latest, postgresqlTrendDatabases,
} from 'sources/cdeadmin_ui/integrations/ddn/figureChoices';

describe('what the monitoring lists offer', () => {
  const names = (items) => items.map(({id, label}) => ({id, label}));
  it('is what the host can draw', () => {
    expect(names(FIREBIRD_ACTIVITY)).toEqual(names(choices.activity));
    expect(RANK_FIELDS).toEqual(choices.ranking);
    expect(names(FIREBIRD_TREND_METRICS)).toEqual(names(choices.trends.firebird));
    expect(names(MYSQL_TREND_METRICS)).toEqual(names(choices.trends.mysql));
    expect(names(POSTGRESQL_TREND_METRICS)).toEqual(names(choices.trends.postgresql));
  });
  it('sends only the newest samples of the chosen window', () => {
    expect(latest({samples: [1, 2, 3], secret: 1}, 2)).toEqual({samples: [2, 3]});
    expect(latest(null, 2)).toEqual({samples: []});
  });
  it('lists databases of the same name separately', () => {
    const sample = {status: 'available', transaction_completed: true, groups: {database: {status: 'available', rows: [
      {datid: '43', datname: 'same'}, {datid: '42', datname: 'same'}, {datid: '0', datname: 'none'}]}}};
    expect(postgresqlTrendDatabases({samples: [sample]})).toEqual([{id: '42', name: 'same'}, {id: '43', name: 'same'}]);
  });
});
