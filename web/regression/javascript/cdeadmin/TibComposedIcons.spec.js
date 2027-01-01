/////////////////////////////////////////////////////////////
//
// ScratchBird Studio — Composed TiB icons
//
// Copyright (C) 2026, The ScratchBird Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {TIB_THREE_TONE_COMPONENTS} from 'sources/cdeadmin_ui/icons/tibThreeToneCatalog';
import {TIB_COMPOSED_RECIPES} from 'sources/cdeadmin_ui/icons/tibComposedRecipes';
import {composeIcon, composeTibIcons, isComposedBadge, isComposedMotif, slugOfLabel} from 'sources/cdeadmin_ui/icons/tibComposedIcons';

describe('composed TiB icons', () => {
  it('has a recipe with a known motif and badge for every control name', () => {
    expect(TIB_COMPOSED_RECIPES.length).toBeGreaterThan(900);
    TIB_COMPOSED_RECIPES.forEach(([label, motif, badge, tag]) => {
      expect(label).toBeTruthy();
      expect(isComposedMotif(motif)).toBe(true);
      expect(isComposedBadge(badge)).toBe(true);
      if (badge && badge.startsWith('m:')) expect(isComposedMotif(badge.slice(2))).toBe(true);
      if (tag) expect(tag.length).toBeLessThanOrEqual(4);
    });
  });

  it('gives every recipe its own look and its own key', () => {
    const seenKeys = new Map();
    const seenLooks = new Map();
    TIB_COMPOSED_RECIPES.forEach((r) => {
      const slug = slugOfLabel(r[0]);
      if (seenKeys.has(slug)) return; // a second spelling of one label shares its icon
      seenKeys.set(slug, r[0]);
      const look = JSON.stringify(composeIcon(r).nodes);
      expect(seenLooks.has(look) ? `${r[0]} looks like ${seenLooks.get(look)}` : 'distinct').toBe('distinct');
      seenLooks.set(look, r[0]);
    });
  });

  it('is available in the catalog, and a hand-drawn key wins', () => {
    TIB_COMPOSED_RECIPES.forEach(([label]) => {
      expect(TIB_THREE_TONE_COMPONENTS[slugOfLabel(label)]).toBeDefined();
    });
    const composed = composeTibIcons([['Export PDF', 'fmt:PDF', 'out']], {export_pdf: {label: 'hand', nodes: []}});
    expect(composed.export_pdf).toBeUndefined();
  });

  it('draws an svg for a composed icon', () => {
    const entry = TIB_THREE_TONE_COMPONENTS.export_pdf;
    expect(entry.key).toBe('tib.export_pdf');
    expect(typeof entry.component).toBe('function');
  });
});
