/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {chosenColor, contrastText, formatNumber, makeNumberFormatter, shade} from 'sources/cdeadmin_ui/integrations/ddn/chartFormat';

describe('chart number formats', () => {
  it('keeps the card as it always looked when there is no format', () => {
    const f = makeNumberFormatter(undefined, 'en-US');
    expect(f.full(1234567)).toBe('1,234,567');
    expect(f.short(1500)).toBe('1.5k');
    expect(f.short(42)).toBe('42');
    expect(makeNumberFormatter({}, 'en-US').short(1500)).toBe('1.5k');
  });

  it('writes decimals, prefix and suffix, with grouped digits', () => {
    expect(formatNumber(1234.5, {decimals: 2, prefix: '$'}, 'en-US')).toBe('$1,234.50');
    expect(formatNumber(1234.5, {decimals: 0, suffix: ' units'}, 'en-US')).toBe('1,235 units');
    expect(formatNumber(3.14159, {}, 'en-US')).toBe('3.14');                       // automatic: at most two decimals
    expect(formatNumber(-5, {prefix: '$', decimals: 1}, 'en-US')).toBe('-$5.0');
  });

  it('writes a share as a percent and a big number compactly', () => {
    expect(formatNumber(0.256, {percent: true, decimals: 1}, 'en-US')).toBe('25.6%');
    expect(formatNumber(1500000, {compact: true}, 'en-US')).toBe('1.5M');
    expect(formatNumber(2500, {compact: true, prefix: '$', decimals: 2}, 'en-US')).toBe('$2.50k');
    expect(formatNumber(999, {compact: true}, 'en-US')).toBe('999');
    expect(formatNumber(-3200000000, {compact: true}, 'en-US')).toBe('-3.2B');
  });

  it('uses the same writer for headline and bar label once a format is chosen', () => {
    const f = makeNumberFormatter({decimals: 1, suffix: '%'}, 'en-US');
    expect(f.full(12)).toBe('12.0%');
    expect(f.short(12)).toBe('12.0%');
  });

  it('leaves what is not a number as text', () => {
    expect(formatNumber('n/a', {decimals: 2})).toBe('n/a');
    expect(formatNumber(null, {})).toBe('');
  });
});

describe('chart colour', () => {
  it('accepts only a six-digit hex colour', () => {
    expect(chosenColor({color: '#2563EB'})).toBe('#2563eb');
    for (const bad of ['red', '#12345', '#12345g', 'url(#x)', '', null, 5]) expect(chosenColor({color: bad})).toBeNull();
    expect(chosenColor(undefined)).toBeNull();
  });

  it('derives a darker tone for the points of a line', () => {
    expect(shade('#808080', -0.5)).toBe('#404040');
    expect(shade('#000000', 1)).toBe('#ffffff');
    expect(shade('#ff0000', 0)).toBe('#ff0000');
  });
});

describe('text colour on a fill', () => {
  it('is dark on a light fill and white on a dark one', () => {
    expect(contrastText('#fde68a')).toBe('#0f172a');
    expect(contrastText('#ffffff')).toBe('#0f172a');
    expect(contrastText('#7f1d1d')).toBe('#ffffff');
    expect(contrastText('#000000')).toBe('#ffffff');
  });

  it('falls back to the normal text colour for anything that is not a hex colour', () => {
    expect(contrastText('red')).toBe('#1e293b');
    expect(contrastText(null)).toBe('#1e293b');
  });
});
