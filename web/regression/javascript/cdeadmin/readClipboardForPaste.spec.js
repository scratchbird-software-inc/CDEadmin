/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {readClipboardForPaste} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/dataEditSurfaceHelpers';

describe('readClipboardForPaste', () => {
  it('returns the clipboard text', async () => {
    await expect(readClipboardForPaste({readText: () => Promise.resolve('Toronto')})).resolves.toBe('Toronto');
  });

  it('keeps an empty clipboard as an empty string', async () => {
    await expect(readClipboardForPaste({readText: () => Promise.resolve('')})).resolves.toBe('');
  });

  it('stops with a message when the browser refuses, instead of returning an empty value', async () => {
    await expect(readClipboardForPaste({readText: () => Promise.reject(new Error('denied'))}))
      .rejects.toThrow(/did not allow reading the clipboard/);
  });

  it('stops with a message when the page has no clipboard reader', async () => {
    await expect(readClipboardForPaste({})).rejects.toThrow(/does not let the page read the clipboard/);
    await expect(readClipboardForPaste(null)).rejects.toThrow(/does not let the page read the clipboard/);
  });
});
