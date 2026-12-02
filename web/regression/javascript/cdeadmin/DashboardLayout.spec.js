import {
  GRID_COLUMNS, addCard, addTab, canRedo, canUndo, cardsOfTab, firstFree, gridStyle, history, moveCard, moveToTab, record, redo, removeCard,
  removeTab, resizeCard, undo,
} from 'sources/cdeadmin_ui/modules/bi_jobs/dashboardLayout';

const card = (id, x, y, w, h, tab = 'main') => ({id, kind: 'display', display: id, tab, x, y, w, h});

describe('dashboard grid', () => {
  it('places new cards in the first free spot, row by row, on the tab they are added to', () => {
    let cards = [];
    for (let i = 0; i < 3; i += 1) cards = addCard(cards, {kind: 'display', display: `d${i}`}, 'main').cards;
    expect(cards.map((c) => [c.x, c.y, c.w, c.h])).toEqual([[0, 0, 12, 8], [12, 0, 12, 8], [0, 8, 12, 8]]);
    expect(new Set(cards.map((c) => c.id)).size).toBe(3);
    expect(addCard(cards, {kind: 'text', text: 'hi', w: 24, h: 2}, 'other').cards.pop()).toMatchObject({x: 0, y: 0, w: 24, tab: 'other'});
    expect(firstFree([card('a', 0, 0, 24, 4)], 'main', 6, 3)).toEqual({x: 0, y: 4, w: 6, h: 3});
  });

  it('moves and resizes inside the grid and refuses a change that leaves it or covers another card', () => {
    const cards = [card('a', 0, 0, 12, 4), card('b', 12, 0, 12, 4)];
    expect(moveCard(cards, 'a', 0, 4).cards[0]).toMatchObject({x: 0, y: 4});
    expect(moveCard(cards, 'a', -1, 0)).toMatchObject({ok: false});                           // off the left edge
    expect(moveCard(cards, 'a', 1, 0)).toMatchObject({ok: false, reason: expect.stringMatching(/cover another/)});
    expect(resizeCard(cards, 'b', 1, 0).ok).toBe(false);                                      // past column 24
    expect(resizeCard(cards, 'a', -6, 2).cards[0]).toMatchObject({w: 6, h: 6});
    expect(resizeCard(cards, 'a', -12, 0).ok).toBe(false);                                    // zero width
    expect(resizeCard(cards, 'a', 0, 45).ok).toBe(false);                                     // above 48 high
    expect(moveCard(cards, 'zzz', 1, 0).ok).toBe(false);
  });

  it('allows the same place on different tabs and moves a card to a tab where its place is taken to the next free one', () => {
    const cards = [card('a', 0, 0, 12, 4, 'one'), card('b', 0, 0, 12, 4, 'two')];
    expect(cardsOfTab(cards, 'two').map((c) => c.id)).toEqual(['b']);
    const moved = moveToTab(cards, 'a', 'two').cards.find((c) => c.id === 'a');
    expect(moved).toMatchObject({tab: 'two', x: 12, y: 0});
    expect(gridStyle({x: 0, y: 2, w: 12, h: 4})).toEqual({gridColumn: '1 / span 12', gridRow: '3 / span 4'});
    expect(GRID_COLUMNS).toBe(24);
  });

  it('keeps 1 to 16 tabs, gives each an id from its title and moves the cards of a removed tab to the first tab', () => {
    let tabs = [{id: 'main', title: 'Main'}];
    const added = addTab(tabs, 'Q4 Sales!');
    tabs = added.tabs;
    expect(added.id).toBe('q4-sales');
    expect(addTab(tabs, 'Q4 Sales').id).toBe('q4-sales-2');
    expect(addTab(Array.from({length: 16}, (_, i) => ({id: `t${i}`, title: 't'})), 'x').ok).toBe(false);
    const cards = [card('a', 0, 0, 12, 4, 'main'), card('b', 0, 0, 12, 4, 'q4-sales')];
    const removed = removeTab(tabs, cards, 'q4-sales');
    expect(removed.tabs.map((t) => t.id)).toEqual(['main']);
    expect(removed.cards.map((c) => c.tab)).toEqual(['main', 'main']);                       // nothing is lost
    expect(removeTab([{id: 'main', title: 'Main'}], cards, 'main').ok).toBe(false);
    expect(removeCard(cards, 'a').map((c) => c.id)).toEqual(['b']);
  });

  it('undoes and redoes, and a change after an undo drops what was undone', () => {
    let h = history([]);
    h = record(h, [1]);
    h = record(h, [1, 2]);
    expect([canUndo(h), canRedo(h)]).toEqual([true, false]);
    h = undo(h);
    expect(h.present).toEqual([1]);
    h = redo(h);
    expect(h.present).toEqual([1, 2]);
    h = undo(undo(h));
    expect(h.present).toEqual([]);
    expect(undo(h)).toBe(h);                                                                  // nothing more to undo
    h = record(h, [9]);
    expect(canRedo(h)).toBe(false);
    expect(record(h, h.present)).toBe(h);                                                     // no change, no step
    expect(record(record(record(history(0, 2), 1), 2), 3).past).toEqual([1, 2]);                // the history is bounded
  });
});
