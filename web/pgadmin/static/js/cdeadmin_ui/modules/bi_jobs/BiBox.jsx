/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The design system's Box takes only a fixed list of `sx` keys and drops the rest without a word: the font size, weight and colour,
 * borders, the grid columns of a dashboard and the border collapse of a table were never drawn in the BI screens. This Box passes
 * every other `sx` key through as an inline style; the keys Box handles still go to Box. Spacing numbers are in 8px units, as in Box.
 */

import {forwardRef} from 'react';
import PropTypes from 'prop-types';
import {Box as BaseBox} from '../../primitives/Layout';

/** The `sx` keys the design system's Box already draws. */
export const BOX_KEYS = new Set([
  'display', 'flex', 'flexDirection', 'flexWrap', 'alignItems', 'justifyContent', 'gap', 'p', 'px', 'py', 'pt', 'pb', 'pl', 'pr', 'm', 'mt', 'mb', 'ml', 'mr',
  'minWidth', 'maxWidth', 'minHeight', 'maxHeight', 'width', 'height', 'overflow', 'position',
]);
const SPACED = new Set(['margin', 'marginTop', 'marginBottom', 'marginLeft', 'marginRight', 'padding', 'paddingTop', 'paddingBottom', 'paddingLeft', 'paddingRight']);

/** The inline style for the `sx` keys Box does not draw, and the `sx` for the ones it does. */
export function splitSx(sx) {
  const kept = {};
  const style = {};
  Object.entries(sx || {}).forEach(([key, value]) => {
    if (BOX_KEYS.has(key)) kept[key] = value;
    else style[key] = SPACED.has(key) && typeof value === 'number' && value !== 0 ? `${value * 8}px` : value;
  });
  return {kept, style};
}

export const Box = forwardRef(function BiBox({sx, style, ...props}, ref) {
  if (!sx || typeof sx !== 'object') return <BaseBox ref={ref} sx={sx} style={style} {...props} />;
  const {kept, style: extra} = splitSx(sx);
  return <BaseBox ref={ref} sx={kept} style={{...extra, ...style}} {...props} />;
});

Box.displayName = 'BiBox';
Box.propTypes = {sx: PropTypes.object, style: PropTypes.object};
