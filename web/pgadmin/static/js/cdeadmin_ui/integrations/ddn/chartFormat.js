/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * How a chart card writes numbers and chooses its colour, from the typed settings a BI display carries. With no setting the card looks as it
 * always did, so hosts that pass none are unaffected.
 */

const UNITS = [[1e9, 'B'], [1e6, 'M'], [1e3, 'k']];

function plain(n, decimals, locale) {
  if (decimals === undefined || decimals === null) {
    return n.toLocaleString(locale, {maximumFractionDigits: 2});
  }
  return n.toLocaleString(locale, {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
}

/** One number written by a number format (`{decimals, prefix, suffix, compact, percent}`). */
export function formatNumber(value, nf = {}, locale = undefined) {
  if (value === null || value === undefined || value === '') return '';
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  const {decimals, prefix = '', suffix = '', compact = false, percent = false} = nf || {};
  let n = percent ? number * 100 : number;
  const sign = n < 0 ? '-' : '';
  n = Math.abs(n);
  let unit = '';
  if (compact) {
    const found = UNITS.find(([size]) => n >= size);
    if (found) { n /= found[0]; unit = found[1]; }
  }
  const text = compact && (decimals === undefined || decimals === null)
    ? n.toLocaleString(locale, {maximumFractionDigits: unit ? 1 : 2})
    : plain(n, decimals, locale);
  return `${sign}${prefix}${text}${unit}${percent ? '%' : ''}${suffix}`;
}

/**
 * The two writers a chart card needs: `full` for a headline, a legend or a table cell, and `short` for the label above a bar. Without a number
 * format they are what the card always showed (grouped digits, and thousands as 1.5k above a bar).
 */
export function makeNumberFormatter(nf, locale = undefined) {
  if (nf && typeof nf === 'object' && Object.keys(nf).length) {
    const write = (v) => formatNumber(v, nf, locale);
    return {full: write, short: write};
  }
  return {
    full: (v) => Number(v).toLocaleString(locale),
    short: (v) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1)}k` : String(v)),
  };
}

/** The single colour a display asked for as a safe hex string, or `null` to keep the palette. */
export function chosenColor(settings) {
  const c = settings && typeof settings.color === 'string' ? settings.color.trim() : '';
  return /^#[0-9a-fA-F]{6}$/.test(c) ? c.toLowerCase() : null;
}

/** A darker or lighter tone of a hex colour, for the points and the fill that go with a line (`amount` from -1 to 1). */
export function shade(hex, amount) {
  const n = parseInt(hex.slice(1), 16);
  const part = (shift) => {
    const v = (n >> shift) & 255;
    const out = amount < 0 ? v * (1 + amount) : v + (255 - v) * amount;
    return Math.max(0, Math.min(255, Math.round(out)));
  };
  return `#${[16, 8, 0].map((s) => part(s).toString(16).padStart(2, '0')).join('')}`;
}

/** Text colour that stays readable on a hex background: dark on a light fill, white on a dark one. */
export function contrastText(hex) {
  const c = typeof hex === 'string' && /^#[0-9a-fA-F]{6}$/.test(hex) ? parseInt(hex.slice(1), 16) : null;
  if (c === null) return '#1e293b';
  const [r, g, b] = [(c >> 16) & 255, (c >> 8) & 255, c & 255];
  return (r * 299 + g * 587 + b * 114) / 1000 >= 140 ? '#0f172a' : '#ffffff';
}
