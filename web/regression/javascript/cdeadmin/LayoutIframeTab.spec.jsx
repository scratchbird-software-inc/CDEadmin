/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render} from '@testing-library/react';
import LayoutIframeTab from '../../../pgadmin/static/js/helpers/Layout/LayoutIframeTab';

describe('LayoutIframeTab inside the project shell (G1)', () => {
  it('mounts when no ancestor carries the target id, so Browse data and Query Tool tabs render', () => {
    const frame = jest.spyOn(window, 'requestAnimationFrame').mockImplementation(() => 0);
    expect(() => render(<LayoutIframeTab target="id-query-tool-1" src="/about:blank" />)).not.toThrow();
    frame.mockRestore();
  });
});
