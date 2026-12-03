/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {autoScaleForViewport} from 'sources/cdeadmin_ui/shell/ProjectShell';

describe('interface scale for the window size', () => {
  it('does not scale a window of 1280 x 800 or larger', () => {
    expect(autoScaleForViewport(1280, 1024)).toBe(1);
    expect(autoScaleForViewport(1920, 1080)).toBe(1);
    expect(autoScaleForViewport(1280, 800)).toBe(1);
  });

  it('shrinks proportionally in a smaller window, to a floor of 0.7', () => {
    expect(autoScaleForViewport(1024, 768)).toBe(0.8);
    expect(autoScaleForViewport(1024, 1024)).toBe(0.8);
    expect(autoScaleForViewport(1366, 768)).toBe(0.96);
    expect(autoScaleForViewport(640, 480)).toBe(0.7);
  });

  it('leaves the scale alone when the size is unknown', () => {
    expect(autoScaleForViewport(0, 0)).toBe(1);
    expect(autoScaleForViewport(undefined, 800)).toBe(1);
  });
});
