import {openMenuByName} from 'sources/cdeadmin_ui/shell/useKeyboardDispatch';

describe('opening a menu from its key', () => {
  const bar = (names) => {
    document.body.innerHTML = `<div role="menubar">${names.map((n) => `<button data-menu-name="${n}"></button>`).join('')}</div>`;
    const clicked = [];
    document.querySelectorAll('[data-menu-name]').forEach((b) => b.addEventListener('click', () => clicked.push(b.dataset.menuName)));
    return clicked;
  };

  it('opens the menu of that name', () => {
    const clicked = bar(['edit', 'view']);
    expect(openMenuByName('view')).toBe(true);
    expect(clicked).toEqual(['view']);
  });

  it('opens the Query menu for the Run key in a window that has no Run menu', () => {
    const clicked = bar(['query', 'edit']);
    expect(openMenuByName('run')).toBe(true);
    expect(clicked).toEqual(['query']);
  });

  it('prefers a real Run menu to the stand-in', () => {
    const clicked = bar(['query', 'run']);
    expect(openMenuByName('run')).toBe(true);
    expect(clicked).toEqual(['run']);
  });

  it('returns false when the window has neither', () => {
    const clicked = bar(['edit', 'view']);
    expect(openMenuByName('run')).toBe(false);
    expect(openMenuByName('object')).toBe(false);
    expect(clicked).toEqual([]);
  });

  it('returns false when there is no menu bar', () => {
    document.body.innerHTML = '';
    expect(openMenuByName('edit')).toBe(false);
  });
});
