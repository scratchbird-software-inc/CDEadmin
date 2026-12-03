import {cubeEngineFromProvider} from 'sources/cdeadmin_ui/integrations/ddn/CubesNavigator';

describe('cube engine from the source table', () => {
  it('maps provider ids to the dialects the cube designer offers', () => {
    expect(cubeEngineFromProvider('sqlite-native')).toBe('sqlite');
    expect(cubeEngineFromProvider('firebird')).toBe('firebird');
    expect(cubeEngineFromProvider('mariadb')).toBe('mariadb');
  });
  it('leaves the engine empty for an unknown provider', () => {
    expect(cubeEngineFromProvider('oracle')).toBe('');
    expect(cubeEngineFromProvider(undefined)).toBe('');
  });
});
