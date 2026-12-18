import React from 'react';
import {render, screen} from '@testing-library/react';
import '@testing-library/jest-dom';
import {sqlSurfaceDeclaration} from '../../../pgadmin/static/js/cdeadmin_ui/editors/sqlLanguageProfiles';
import {useSqlSurfaceExtension} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/sqlSurfaceExtensions';

const ENGINE_NAMES = /PostgreSQL|Postgres|MySQL|MariaDB|Firebird|SQLite|DuckDB/i;

function Probe({profile, engine}) {
  const ext = useSqlSurfaceExtension(profile, engine);
  const items = ext.menuItems('sql', false);
  return <ul>{items.map((i) => <li key={i.id} data-testid="item">{i.label}</li>)}</ul>;
}

describe('SQL Editor surface declarations', () => {
  it('declares commands for the six engines, found by profile or engine id, with or without suffix', () => {
    for (const key of ['mysql', 'mariadb', 'postgresql', 'sqlite', 'duckdb', 'firebird']) {
      expect(sqlSurfaceDeclaration(key, '').id).toBe(key);
      expect(sqlSurfaceDeclaration(`${key}-sql`, 'relational').id).toBe(key);
      expect(sqlSurfaceDeclaration('', `${key}-native`).id).toBe(key);
    }
    expect(sqlSurfaceDeclaration('firebird-embedded', '').id).toBe('firebird');
    expect(sqlSurfaceDeclaration('tidb-sql', 'tidb')).toBeNull();
  });

  it('labels name the action, never the engine, and carry no shortcut', () => {
    for (const key of ['mysql', 'mariadb', 'postgresql', 'sqlite', 'duckdb', 'firebird']) {
      for (const command of sqlSurfaceDeclaration(key).commands) {
        expect(command.label).not.toMatch(ENGINE_NAMES);
        expect(command.label).not.toMatch(/\((F\d+|Ctrl|Alt)/);
      }
    }
  });

  it('puts the declared commands in the Query menu and none for an engine without a declaration', () => {
    const {unmount} = render(<Probe profile="mariadb-sql" engine="mariadb" />);
    expect(screen.getAllByTestId('item').map((n) => n.textContent)).toEqual([
      'Run ANALYZE FORMAT=JSON (Executes Statement)…',
      'Session Variables, Flagsets & Context…',
    ]);
    unmount();
    render(<Probe profile="tidb-sql" engine="tidb" />);
    expect(screen.queryAllByTestId('item')).toHaveLength(0);
  });
});
