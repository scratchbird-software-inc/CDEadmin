/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render} from '@testing-library/react';
import {Box} from 'sources/cdeadmin_ui/modules/bi_jobs/BiBox';
import {splitSx} from 'sources/cdeadmin_ui/modules/bi_jobs/BiBox';

describe('BI Box', () => {
  it('draws the sx keys the design system Box drops, and still lets it draw its own', () => {
    const {container} = render(<Box sx={{display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 1, fontWeight: 600, fontSize: '0.8rem',
      color: 'var(--sr-text-muted)', borderBottom: '1px solid red', padding: 1, margin: 0, px: 2}}>x</Box>);
    const style = container.firstChild.style;
    expect(style.display).toBe('grid');
    expect(style.gridTemplateColumns).toBe('repeat(3, minmax(0, 1fr))');
    expect(style.gap).toBe('8px');                                            // Box's own key, in its own units
    expect(style.fontWeight).toBe('600');
    expect(style.fontSize).toBe('0.8rem');
    expect(style.borderBottom).toBe('1px solid red');
    expect(style.padding).toBe('8px');                                        // spacing numbers are 8px units, as in Box
    expect(style.margin).toMatch(/^0(px)?$/);
    expect(style.paddingInline).toBe('16px');
  });

  it('lets a style prop win over sx, and works with no sx at all', () => {
    const {container} = render(<><Box sx={{fontWeight: 600}} style={{fontWeight: 400}}>a</Box><Box>b</Box></>);
    expect(container.children[0].style.fontWeight).toBe('400');
    expect(container.children[1].textContent).toBe('b');
  });

  it('splits the keys', () => {
    expect(splitSx({gap: 1, color: 'red', paddingLeft: 2})).toEqual({kept: {gap: 1}, style: {color: 'red', paddingLeft: '16px'}});
  });
});
