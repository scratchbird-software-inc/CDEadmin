/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Paints the marks the host computed for a chart card (design_store/bi_chart_marks.py). Nothing is measured, scaled or laid out here: each mark
 * is a rect, path, circle, line or text with its final coordinates in the card body, and a mark that carries a label is clickable like any other.
 */

import PropTypes from 'prop-types';

export function HostMarks({marks, x, y, markProps, markOpacity}) {
  return (
    <g transform={`translate(${x} ${y})`} data-host-marks="true">
      {marks.map((m, i) => {
        const pick = m.label !== undefined ? {...markProps({label: String(m.label), value: m.value}, i)} : {};
        const opacity = m.label !== undefined ? markOpacity({label: String(m.label)}) * (m.opacity ?? 1) : (m.opacity ?? 1);
        if (m.kind === 'rect') return <rect key={i} x={m.x} y={m.y} width={m.w} height={m.h} rx={m.rx} fill={m.fill} opacity={opacity} {...pick} />;
        if (m.kind === 'circle') return <circle key={i} cx={m.cx} cy={m.cy} r={m.r} fill={m.fill} stroke={m.stroke} opacity={opacity} {...pick} />;
        if (m.kind === 'path') {
          return <path key={i} d={m.d} fill={m.fill} stroke={m.stroke} strokeWidth={m.width} opacity={opacity} strokeLinejoin="round" {...pick} />;
        }
        if (m.kind === 'line') return <line key={i} x1={m.x1} y1={m.y1} x2={m.x2} y2={m.y2} stroke={m.stroke} strokeWidth={m.width} strokeDasharray={m.dash} />;
        if (m.kind === 'text') {
          return <text key={i} x={m.x} y={m.y} fontSize={m.size} fill={m.fill} textAnchor={m.anchor} fontWeight={m.weight}>{m.text}</text>;
        }
        return null;
      })}
    </g>
  );
}

HostMarks.propTypes = {
  marks: PropTypes.array.isRequired, x: PropTypes.number.isRequired, y: PropTypes.number.isRequired,
  markProps: PropTypes.func.isRequired, markOpacity: PropTypes.func.isRequired,
};
