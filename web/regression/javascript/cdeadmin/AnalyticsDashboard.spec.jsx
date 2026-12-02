/*
 * The dashboard designer and viewer of Analytics (docs/ANALYTICS_MODULE.md AN-DASH-01 to 09, AN-Q-16). The grid rules are in DashboardLayout.spec.js and
 * tools/tests/test_bi_job_display.py; these tests check what the person sees and what is sent.
 */
import {useState} from 'react';
import {act, fireEvent, render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {DashboardDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/DashboardDialog';
import {DashboardView} from 'sources/cdeadmin_ui/modules/bi_jobs/DashboardView';
import {MarkdownView} from 'sources/cdeadmin_ui/modules/bi_jobs/MarkdownView';

const seen = [];
jest.mock('sources/cdeadmin_ui/modules/bi_jobs/DisplayView', () => ({
  DisplayView: (props) => {
    seen.push({name: props.display.name, filters: props.filters, refreshKey: props.refreshKey});
    return <div data-testid={`display-${props.display.name}`}>{props.display.name}</div>;
  },
}));

const JOB = {job_id: 'j1', displays: [{name: 'By region', chart_type: 'bar', datasources: ['orders']}, {name: 'Table', chart_type: 'table', datasources: ['orders']}],
  datasources: [{name: 'orders', columns: [{name: 'region'}, {name: 'amount'}, {name: 'name'}]}]};

describe('dashboard designer', () => {
  const originalHeight = window.innerHeight;
  beforeAll(() => { window.innerHeight = 1800; });
  afterAll(() => { window.innerHeight = originalHeight; });
  const Designer = withTheme(DashboardDialog);

  function choose(label, option) {
    fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: option}));
  }

  it('builds a dashboard on a grid with a display, text and a metric panel, and saves cards, tabs, filters and links', async () => {
    const onSave = jest.fn();
    render(<Designer open job={JOB} dashboard={null} onSave={onSave} onClose={jest.fn()} />);
    fireEvent.change(screen.getByLabelText(/^Name/), {target: {value: 'Ops'}});
    expect(screen.getByRole('button', {name: 'Save dashboard'})).toBeDisabled();                    // a dashboard has at least one card
    fireEvent.click(screen.getByRole('button', {name: 'Add display card'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add text card'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add metric panel'}));
    expect(screen.getByRole('button', {name: 'By region (display)'})).toBeInTheDocument();
    expect(screen.getByText('3/100 cards')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Add tab'}));
    fireEvent.click(screen.getByRole('tab', {name: 'Main'}));
    // filters keep their settings
    fireEvent.click(screen.getByRole('tab', {name: 'Filters'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add filter'}));
    choose('Kind 1', 'Number range');
    expect(screen.getByRole('combobox', {name: 'Control 1'})).toHaveTextContent('From and to');
    fireEvent.click(screen.getByLabelText('Pinned by the author'));
    fireEvent.click(screen.getByRole('tab', {name: 'Links & refresh'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add link'}));
    fireEvent.change(screen.getByLabelText('Link text 1'), {target: {value: 'Docs'}});
    fireEvent.change(screen.getByLabelText('Address 1'), {target: {value: 'https://example.com'}});
    choose('Refresh the displays automatically', 'Every minute');
    await act(async () => {});
    fireEvent.click(screen.getByRole('button', {name: 'Save dashboard'}));
    const saved = onSave.mock.calls[0][0];
    expect(saved).toMatchObject({name: 'Ops', auto_refresh: 60, links: [{label: 'Docs', href: 'https://example.com'}]});
    expect(saved.tabs.map((t) => t.title)).toEqual(['Main', 'Tab 2']);
    expect(saved.cards.map((c) => [c.kind, c.x, c.y, c.w, c.h, c.tab])).toEqual([['display', 0, 0, 12, 8, 'main'], ['text', 0, 8, 24, 3, 'main'], ['metric', 12, 0, 6, 4, 'main']]);
    expect(saved.filters).toEqual([{column: 'region', label: 'region', type: 'number', widget: 'range', pinned: true}]);
  });

  it('moves a card with the buttons, says why a move that would cover another card is refused, and undoes and redoes', () => {
    const board = {name: 'B', tabs: [{id: 'main', title: 'Main'}], filters: [], links: [],
      cards: [{id: 'a', kind: 'display', display: 'By region', tab: 'main', x: 0, y: 0, w: 12, h: 4}, {id: 'b', kind: 'display', display: 'Table', tab: 'main', x: 12, y: 0, w: 12, h: 4}]};
    render(<Designer open job={JOB} dashboard={board} onSave={jest.fn()} onClose={jest.fn()} />);
    fireEvent.click(screen.getByRole('button', {name: 'By region (display)'}));
    const group = screen.getByRole('group', {name: 'Selected card'});
    fireEvent.click(within(group).getByRole('button', {name: 'Move right'}));
    expect(screen.getByText('The card would leave the grid or cover another card.')).toBeInTheDocument();
    fireEvent.click(within(group).getByRole('button', {name: 'Move down'}));
    expect(within(group).getByText('x 0, y 1, 12 wide, 4 high')).toBeInTheDocument();
    fireEvent.click(within(group).getByRole('button', {name: 'Narrower'}));
    expect(within(group).getByText('x 0, y 1, 11 wide, 4 high')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Undo'}));
    expect(within(screen.getByRole('group', {name: 'Selected card'})).getByText('x 0, y 1, 12 wide, 4 high')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Redo'}));
    expect(within(screen.getByRole('group', {name: 'Selected card'})).getByText('x 0, y 1, 11 wide, 4 high')).toBeInTheDocument();
    fireEvent.click(within(screen.getByRole('group', {name: 'Selected card'})).getByRole('button', {name: 'Remove card'}));
    expect(screen.queryByRole('button', {name: 'By region (display)'})).not.toBeInTheDocument();
  });

  it('drags a card by whole grid cells and its corner to resize, refuses a drop onto another card, and the buttons stay the way without a pointer', () => {
    const board = {name: 'B', tabs: [{id: 'main', title: 'Main'}], filters: [], links: [],
      cards: [{id: 'a', kind: 'display', display: 'By region', tab: 'main', x: 0, y: 0, w: 6, h: 4}, {id: 'b', kind: 'display', display: 'Table', tab: 'main', x: 12, y: 0, w: 6, h: 4}]};
    render(<Designer open job={JOB} dashboard={board} onSave={jest.fn()} onClose={jest.fn()} />);
    const grid = screen.getByRole('group', {name: 'Dashboard grid'});
    grid.getBoundingClientRect = () => ({width: 244, height: 300, left: 0, top: 0, right: 244, bottom: 300});            // 24 columns of 10 px
    const card = screen.getByRole('button', {name: 'By region (display)'});
    fireEvent.pointerDown(card, {clientX: 5, clientY: 5});
    fireEvent.pointerUp(grid, {clientX: 35, clientY: 5 + 48});                                                    // 3 columns right, 2 rows down
    const info = () => within(screen.getByRole('group', {name: 'Selected card'})).getByText(/^x \d+/).textContent;
    expect(info()).toBe('x 3, y 2, 6 wide, 4 high');
    fireEvent.pointerDown(card.querySelector('[data-resize-handle="a"]'), {clientX: 100, clientY: 100});
    fireEvent.pointerUp(grid, {clientX: 120, clientY: 100});                                                      // two columns wider
    expect(info()).toBe('x 3, y 2, 8 wide, 4 high');
    fireEvent.pointerDown(card, {clientX: 5, clientY: 5});
    fireEvent.pointerUp(grid, {clientX: 95, clientY: 5});                                                         // 9 columns right: onto card b
    expect(screen.getByText('The card would leave the grid or cover another card.')).toBeInTheDocument();
    expect(info()).toBe('x 3, y 2, 8 wide, 4 high');
  });

  it('opens a saved filter with its type, control, default, pin and targets as they were', () => {
    const board = {name: 'B', tabs: [{id: 'main', title: 'Main'}], links: [],
      cards: [{id: 'a', kind: 'display', display: 'By region', tab: 'main', x: 0, y: 0, w: 12, h: 4}, {id: 'b', kind: 'display', display: 'Table', tab: 'main', x: 12, y: 0, w: 12, h: 4}],
      filters: [{column: 'region', label: 'Region', type: 'values', widget: 'multi', default: ['EMEA'], pinned: true, targets: ['By region']}]};
    const onSave = jest.fn();
    render(<Designer open job={JOB} dashboard={board} onSave={onSave} onClose={jest.fn()} />);
    fireEvent.click(screen.getByRole('tab', {name: 'Filters'}));
    expect(screen.getByRole('combobox', {name: 'Kind 1'})).toHaveTextContent('Choose from values');
    expect(screen.getByRole('combobox', {name: 'Control 1'})).toHaveTextContent('Several values');
    expect(screen.getByLabelText('Default 1')).toHaveValue('EMEA');
    expect(screen.getByLabelText('Pinned by the author')).toBeChecked();
    fireEvent.click(screen.getByRole('button', {name: 'Save dashboard'}));
    expect(onSave.mock.calls[0][0].filters).toEqual(board.filters);                                  // saving changes nothing
  });
});

describe('dashboard viewer', () => {
  const View = withTheme(DashboardView);
  const board = {id: 'd1', name: 'Ops', title: 'Operations', auto_refresh: 0, links: [{label: 'Docs', href: 'https://example.com'}],
    tabs: [{id: 'main', title: 'Main'}, {id: 'notes', title: 'Notes'}],
    cards: [{id: 'a', kind: 'display', display: 'By region', tab: 'main', x: 0, y: 0, w: 12, h: 8}, {id: 'b', kind: 'display', display: 'Table', tab: 'main', x: 12, y: 0, w: 12, h: 8},
      {id: 't', kind: 'text', text: '# Notes\n\n**bold** <script>alert(1)</script> [site](https://a.b) [bad](javascript:alert(1))', tab: 'notes', x: 0, y: 0, w: 24, h: 4},
      {id: 'm', kind: 'metric', title: 'CPU', value: '42', unit: '%', as_of: '2026-12-02', source: 'node1', tab: 'notes', x: 0, y: 4, w: 6, h: 4}],
    filters: [{column: 'region', label: 'Region', type: 'values', widget: 'select', default: 'EMEA', targets: ['By region']},
      {column: 'name', label: 'Name', type: 'text', widget: 'search', pinned: true, default: 'ada'}]};

  function Harness(props) {
    const [typed, setTyped] = useState({});
    return <View client={{}} job={JOB} dashboard={board} typedFilters={typed} setTypedFilters={setTyped} filterOptions={{region: ['EMEA', 'APAC']}} setInter={() => {}} {...props} />;
  }

  beforeEach(() => { seen.length = 0; });

  it('draws the cards of the first tab with the filters its targets allow and the author\'s defaults', () => {
    render(<Harness />);
    expect(screen.getByTestId('display-By region')).toBeInTheDocument();
    expect(screen.getByTestId('display-Table')).toBeInTheDocument();
    const last = (name) => [...seen].reverse().find((s) => s.name === name);
    expect(last('By region').filters).toEqual({region: ['EMEA'], name: {contains: 'ada'}});
    expect(last('Table').filters).toEqual({name: {contains: 'ada'}});                                 // region targets only By region
    expect(screen.getByLabelText('Name (pinned)')).toBeDisabled();                                    // a pinned filter is the author's
    expect(screen.getByRole('link', {name: 'Docs'})).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('shows text as safe markdown and a metric panel as the snapshot it is', () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole('tab', {name: 'Notes'}));
    expect(screen.getByRole('heading', {name: 'Notes'})).toBeInTheDocument();
    expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeInTheDocument();                    // literal text, never markup
    expect(document.querySelector('.sr-markdown script')).toBeNull();
    expect(screen.getByRole('link', {name: 'site'})).toHaveAttribute('href', 'https://a.b');
    expect(screen.queryByRole('link', {name: 'bad'})).not.toBeInTheDocument();                       // a javascript: address is not a link
    expect(screen.getByText('42 %')).toBeInTheDocument();
    expect(screen.getByText('Snapshot as of 2026-12-02, node1')).toBeInTheDocument();
    expect(screen.queryByTestId('display-Table')).not.toBeInTheDocument();                            // the other tab's cards are not drawn
  });

  it('reads the displays again at the automatic refresh interval, and hides the controls in presentation mode', () => {
    jest.useFakeTimers();
    try {
      render(<Harness dashboard={{...board, auto_refresh: 30}} />);
      const before = seen.filter((s) => s.name === 'Table').length;
      act(() => { jest.advanceTimersByTime(30000); });
      const keys = seen.filter((s) => s.name === 'Table').map((s) => s.refreshKey);
      expect(seen.filter((s) => s.name === 'Table').length).toBeGreaterThan(before);
      expect(Math.max(...keys)).toBeGreaterThan(0);
      fireEvent.click(screen.getByRole('button', {name: 'Presentation'}));
      expect(screen.queryByLabelText('Filters')).not.toBeInTheDocument();
      expect(screen.queryByLabelText('Links')).not.toBeInTheDocument();
      expect(screen.getByTestId('display-By region')).toBeInTheDocument();
    } finally {
      jest.useRealTimers();
    }
  });
});

describe('presentation on a wall screen', () => {
  const View = withTheme(DashboardView);
  const board = {id: 'd', name: 'Ops', tabs: [{id: 'main', title: 'Main'}], filters: [], links: [],
    cards: [{id: 'a', kind: 'display', display: 'By region', tab: 'main', x: 0, y: 0, w: 12, h: 8}]};
  function Wall() {
    const [typed, setTyped] = useState({});
    return <View client={{}} job={JOB} dashboard={board} typedFilters={typed} setTypedFilters={setTyped} setInter={() => {}} />;
  }

  it('offers screen sizes only in presentation mode and makes the grid rows taller by the chosen factor', () => {
    seen.length = 0;
    render(<Wall />);
    const grid = () => screen.getByRole('region', {name: 'Dashboard grid'});
    expect(screen.queryByRole('combobox', {name: 'Screen size'})).not.toBeInTheDocument();
    expect(grid().style.gridAutoRows).toBe('28px');
    fireEvent.click(screen.getByRole('button', {name: 'Presentation'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Screen size'}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: 'TV 4K'}));
    expect(grid().style.gridAutoRows).toBe('56px');
    fireEvent.click(screen.getByRole('button', {name: 'Show controls'}));
    expect(grid().style.gridAutoRows).toBe('28px');                                       // leaving presentation returns to normal size
  });
});

describe('markdown view', () => {
  it('never turns text into markup', () => {
    const {container} = render(<MarkdownView text={'<img src=x onerror=alert(1)>\n\n- one\n- two'} />);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelectorAll('li')).toHaveLength(2);
  });
});
