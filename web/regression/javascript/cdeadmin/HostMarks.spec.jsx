/*
 * The canvas paints the marks the host computed (design_store/bi_chart_marks.py); it measures and lays out nothing itself.
 */
import {fireEvent, render} from '@testing-library/react';
import {HostMarks} from 'sources/cdeadmin_ui/integrations/ddn/HostMarks';

const MARKS = [
  {kind: 'line', x1: 0, y1: 90, x2: 200, y2: 90, stroke: '#e2e8f0', width: 1, dash: '3 3'},
  {kind: 'rect', x: 10, y: 20, w: 30, h: 70, fill: '#16a34a', rx: 3, label: 'Up', value: 50},
  {kind: 'path', d: 'M 0 0 L 10 10 Z', stroke: 'none', fill: '#2563eb', width: 2, opacity: 1, label: 'Slice', value: 3},
  {kind: 'circle', cx: 60, cy: 30, r: 5, fill: '#d97706', stroke: 'none', opacity: 0.8, label: 'Dot', value: 7},
  {kind: 'text', x: 25, y: 105, text: 'Up', size: 9.5, fill: '#64748b', anchor: 'middle', weight: 400},
  {kind: 'unknown'},
];

function paint(extra = {}) {
  const picked = [];
  const markProps = (p, i) => ({'data-mark-label': p.label, onClick: () => picked.push([p.label, p.value, i])});
  const utils = render(<svg><HostMarks marks={MARKS} x={18} y={48} markProps={markProps} markOpacity={() => 1} {...extra} /></svg>);
  return {...utils, picked};
}

describe('HostMarks', () => {
  it('paints each primitive at the coordinates it was given, inside the card body', () => {
    const {container} = paint();
    const group = container.querySelector('[data-host-marks]');
    expect(group.getAttribute('transform')).toBe('translate(18 48)');
    expect(group.querySelector('rect')).toMatchObject({});
    const rect = group.querySelector('rect');
    expect([rect.getAttribute('x'), rect.getAttribute('y'), rect.getAttribute('width'), rect.getAttribute('height'), rect.getAttribute('fill')]).toEqual(['10', '20', '30', '70', '#16a34a']);
    expect(group.querySelector('path').getAttribute('d')).toBe('M 0 0 L 10 10 Z');
    expect(group.querySelector('circle').getAttribute('r')).toBe('5');
    expect(group.querySelector('line').getAttribute('stroke-dasharray')).toBe('3 3');
    expect(group.querySelector('text').textContent).toBe('Up');
    expect(group.children).toHaveLength(5);                                           // an unknown kind paints nothing
  });

  it('makes only the marks that carry a label clickable, and reports their label and value', () => {
    const {container, picked} = paint();
    const clickable = container.querySelectorAll('[data-mark-label]');
    expect([...clickable].map((el) => el.getAttribute('data-mark-label'))).toEqual(['Up', 'Slice', 'Dot']);
    fireEvent.click(container.querySelector('rect'));
    fireEvent.click(container.querySelector('circle'));
    expect(picked).toEqual([['Up', 50, 1], ['Dot', 7, 3]]);
  });

  it('dims the marks other than the selected one', () => {
    const {container} = paint({markOpacity: (p) => (p.label === 'Up' ? 1 : 0.35)});
    expect(container.querySelector('rect').getAttribute('opacity')).toBe('1');
    expect(container.querySelector('path').getAttribute('opacity')).toBe('0.35');
    expect(Number(container.querySelector('circle').getAttribute('opacity'))).toBeCloseTo(0.28, 5);       // 0.35 of its own 0.8
  });
});
