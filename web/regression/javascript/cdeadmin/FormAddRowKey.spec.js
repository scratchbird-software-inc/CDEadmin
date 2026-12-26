import {addGridRow} from 'sources/cdeadmin_ui/shell/useKeyboardDispatch';

jest.mock('../../../pgadmin/static/js/api_instance', () => require('./keybindingsApiMock'));

const form = (html) => {
  document.body.innerHTML = `<div role="dialog">${html}</div>`;
  return document.querySelector('[role="dialog"]');
};
const grid = (id, disabled = false) => `<div data-cdeadmin-qa-key="object-editor.grid.${id}">
  <input id="in-${id}"><button data-cdeadmin-qa-key="object-editor.grid.${id}.add" ${disabled ? 'disabled' : ''}>Add</button></div>`;

describe('form grid add-row key', () => {
  it('adds to the grid holding the focus', () => {
    form(grid('a') + grid('b'));
    const hits = [];
    document.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => hits.push(b.dataset.cdeadminQaKey)));
    expect(addGridRow({target: document.getElementById('in-b')}, jest.fn())).toBe(true);
    expect(hits).toEqual(['object-editor.grid.b.add']);
  });

  it('falls back to the first grid that can add', () => {
    form(grid('a', true) + grid('b'));
    const hits = [];
    document.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => hits.push(b.dataset.cdeadminQaKey)));
    addGridRow({target: document.querySelector('[role="dialog"]')}, jest.fn());
    expect(hits).toEqual(['object-editor.grid.b.add']);
  });

  it('says so when the form has no grid to add to', () => {
    form('<input>');
    const notify = jest.fn();
    expect(addGridRow({target: document.body}, notify)).toBe(false);
    expect(notify).toHaveBeenCalledWith('This form has no grid you can add a row to.');
  });
});
