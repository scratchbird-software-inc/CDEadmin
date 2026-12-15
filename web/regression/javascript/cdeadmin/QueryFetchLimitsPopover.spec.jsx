/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render, screen} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {QueryFetchLimitsPopover} from 'sources/cdeadmin_ui/query';

describe('QueryFetchLimitsPopover (G1: the Query Tool result toolbar imports it)', () => {
  it('is exported and renders its trigger', () => {
    expect(typeof QueryFetchLimitsPopover).toBe('function');
    const Component = withTheme(() => (
      <QueryFetchLimitsPopover maxRows={1000} rowsPerStep={100} qaKey="resultset-fetch-limits" />
    ));
    const {container} = render(<Component />);
    expect(container.querySelector('[data-qa="resultset-fetch-limits"]')).not.toBeNull();
    expect(screen.getByLabelText('Fetch limits: 100 rows/step, max 1000')).toBeTruthy();
  });
});
