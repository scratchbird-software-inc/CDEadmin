/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import fs from 'fs';
import path from 'path';
import {render, screen} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {
  FLAG_IDS, STATE_IDS, StatusMark, TONES, countStates, flagMark, isState,
  rollUp, statusMark, unknownTime,
} from 'sources/cdeadmin_ui';

describe('Status vocabulary (docs/UI_PATTERNS.md section 8a)', () => {
  it('gives every state a glyph, a word and a known tone', () => {
    STATE_IDS.forEach((id) => {
      const mark = statusMark(id);
      expect(mark.glyph).not.toEqual('');
      expect(mark.word).not.toEqual('');
      expect(TONES).toContain(mark.tone);
    });
  });

  it('uses the host and service words for the same state', () => {
    expect(statusMark('ok', {kind: 'host'}).word).toEqual('UP');
    expect(statusMark('ok').word).toEqual('OK');
    expect(statusMark('failed', {kind: 'host'}).word).toEqual('DOWN');
    expect(statusMark('failed').word).toEqual('CRITICAL');
  });

  it('keeps the confirmed glyphs', () => {
    expect(statusMark('warning').glyph).toEqual('▲');
    expect(statusMark('unreachable').glyph).toEqual('◇');
    expect(flagMark('acknowledged').glyph).toEqual('✎');
    expect(flagMark('downtime').glyph).toEqual('‖');
  });

  it('never shows an unknown thing as good', () => {
    expect(isState('nonsense')).toBe(false);
    expect(statusMark('nonsense').id).toEqual('unknown');
    expect(statusMark(undefined).tone).toEqual('unknown');
    expect(rollUp([])).toEqual('unknown');
    expect(rollUp(['nonsense'])).toEqual('unknown');
  });

  it('counts unknown, not checked, stale and checks-off as unknown time', () => {
    ['unknown', 'not_checked', 'stale', 'checks_off'].forEach((id) => {
      expect(unknownTime(id)).toBe(true);
    });
    ['ok', 'warning', 'failed', 'flapping', 'unreachable'].forEach((id) => {
      expect(unknownTime(id)).toBe(false);
    });
  });

  it('rolls up to the worst state and ignores states that are not health', () => {
    expect(rollUp(['ok', 'ok', 'warning'])).toEqual('warning');
    expect(rollUp(['ok', 'unknown'])).toEqual('unknown');
    expect(rollUp(['unknown', 'warning'])).toEqual('warning');
    expect(rollUp(['warning', 'unreachable'])).toEqual('unreachable');
    expect(rollUp(['ok', 'failed', 'unknown'])).toEqual('failed');
    expect(rollUp(['idle', 'planned', 'not_reported'])).toEqual('unknown');
    expect(rollUp(['idle', 'ok'])).toEqual('ok');
  });

  it('counts states for a roll-up caption', () => {
    expect(countStates(['ok', 'ok', 'failed', 'whatever']))
      .toEqual({ok: 2, failed: 1, unknown: 1});
  });

  it('renders the glyph and the word, never the glyph alone', () => {
    const Component = withTheme(() => <StatusMark state="failed" kind="host"
      flags={['acknowledged']} />);
    render(<Component />);
    expect(screen.getByText('DOWN')).toBeInTheDocument();
    expect(screen.getByText('ACKNOWLEDGED')).toBeInTheDocument();
    expect(screen.getByText('✕')).toHaveAttribute('aria-hidden', 'true');
  });

  it('adds a detail after the word, for example a stale time', () => {
    const Component = withTheme(() => <StatusMark state="stale"
      detail="not heard since 17:40" />);
    render(<Component />);
    expect(screen.getByText('STALE: not heard since 17:40')).toBeInTheDocument();
  });

  describe('matches the documented table', () => {
    const doc = fs.readFileSync(
      path.join(__dirname, '../../../../docs/UI_PATTERNS.md'), 'utf8');
    const section = doc.slice(doc.indexOf('## 8a. Status vocabulary'),
      doc.indexOf('### Other state sets'));
    const rows = section.split('\n').filter((l) => l.startsWith('| ')
      && !l.startsWith('| ---') && !l.startsWith('| State'))
      .map((l) => l.split('|').map((c) => c.trim()).slice(1, -1));
    const rowFor = (label) => rows.find((r) => r[0] === label);

    const states = {
      ok: 'Good', warning: 'Warning', failed: 'Failed', unknown: 'Unknown',
      not_checked: 'Not checked', stale: 'Stale', checks_off: 'Checks off',
      flapping: 'Flapping', unreachable: 'Unreachable',
      idle: 'Idle or not applicable', planned: 'Planned',
      not_reported: 'Not reported',
    };

    it('lists every state in the code and no other', () => {
      expect(Object.keys(states).sort()).toEqual([...STATE_IDS].sort());
    });

    Object.entries(states).forEach(([id, label]) => {
      it(`has the same glyph for ${id} in the code and the document`, () => {
        const row = rowFor(label);
        expect(row).toBeDefined();
        expect(row[2]).toContain(statusMark(id).glyph);
      });
    });

    it('has the same glyph for each flag', () => {
      expect([...FLAG_IDS].sort()).toEqual(['acknowledged', 'downtime']);
      expect(rowFor('In downtime')[2]).toContain(flagMark('downtime').glyph);
      expect(rowFor('Acknowledged')[2]).toContain(flagMark('acknowledged').glyph);
    });
  });
});
