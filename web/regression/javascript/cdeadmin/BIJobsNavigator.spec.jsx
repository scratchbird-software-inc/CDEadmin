/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {BIJobsSurface} from 'sources/cdeadmin_ui/modules/bi_jobs/BIJobsSurface';

const JOBS = [
  {job_id: 'a', name: 'Sales analysis', type: 'private_local', status: 'WIP', revision: 1, deprecated: false},
  {job_id: 'b', name: 'Quarterly review', type: 'private_local', status: 'PENDING', revision: 1, deprecated: false},
  {job_id: 'c', name: 'Executive KPIs', type: 'private_local', status: 'APPROVED', revision: 1, deprecated: false},
];

function stubClient() {
  const none = () => Promise.resolve([]);
  return {libraryItems: () => Promise.resolve(JOBS), libraryOverview: () => Promise.resolve({collections: [], tags: [], recents: [], trash: {count: 0}}),
    trashList: none, get: () => new Promise(() => {}), listCaches: none, gitSettings: none};
}

describe('BI navigator tree', () => {
  let style;
  beforeEach(() => {
    // The theme's react-aspen override: every direct div child of a .file-tree is the Data Explorer's scroller, absolutely positioned.
    style = document.createElement('style');
    style.textContent = '.file-tree > div:not(.sr-branched-sticky-ancestors) { position: absolute !important; height: 100% !important; top: 0px !important; }';
    document.head.appendChild(style);
  });
  afterEach(() => style.remove());

  it('lays its job rows out one under another, not stacked by the global file-tree rule', async () => {
    const Themed = withTheme(BIJobsSurface);
    const {container} = render(<Themed client={stubClient()} />);
    await waitFor(() => expect(screen.getAllByRole('treeitem').some((r) => /Sales analysis/.test(r.textContent))).toBe(true));
    const tree = container.querySelector('.file-tree');
    const rows = screen.getAllByRole('treeitem');
    rows.forEach((row) => {
      expect(row.parentElement).not.toBe(tree);                     // never a direct child, so the rule cannot reach it
      expect(getComputedStyle(row).position).not.toBe('absolute');
    });
    expect(rows.some((r) => /Sales analysis/.test(r.textContent))).toBe(true);
  });
});
