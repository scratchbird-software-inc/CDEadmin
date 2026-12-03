import {useState} from 'react';
import {fireEvent, render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {StructuredField} from 'sources/cdeadmin_ui/primitives/StructuredField';

function Harness({initial = '', shape, blankWhenEmpty, seen}) {
  const [value, setValue] = useState(initial);
  return <StructuredField label="Edge ordering" value={value} shape={shape}
    blankWhenEmpty={blankWhenEmpty}
    onChange={(event) => { seen.push(event.target.value); setValue(event.target.value); }} />;
}

const Themed = withTheme(Harness);

const mount = (props) => {
  const seen = [];
  render(<Themed seen={seen} {...props} />);
  return seen;
};

describe('StructuredField', () => {
  it('shows existing entries as named, typed controls and no JSON text', () => {
    mount({initial: '{"fields":["timestamp"],"retries":3,"enabled":true}'});
    const group = screen.getByRole('group', {name: 'Edge ordering'});
    expect(within(group).getAllByLabelText('Name').map((el) => el.value))
      .toEqual(['fields', 'retries', 'enabled']);
    expect(within(group).getByDisplayValue('timestamp')).toBeVisible();
    expect(within(group).getByDisplayValue('3')).toBeVisible();
    expect(group.textContent).not.toMatch(/[{}]/);
  });

  it('adds a named entry and reports the value as JSON text', () => {
    const seen = mount({initial: '{}'});
    fireEvent.click(screen.getByRole('button', {name: 'Add entry'}));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'path'}});
    fireEvent.change(screen.getByLabelText('Value'), {target: {value: 'after.email'}});
    expect(JSON.parse(seen[seen.length - 1])).toEqual({path: 'after.email'});
  });

  it('removes an entry', () => {
    const seen = mount({initial: '{"a":"1","b":"2"}'});
    fireEvent.click(screen.getAllByRole('button', {name: 'Remove'})[0]);
    expect(JSON.parse(seen[seen.length - 1])).toEqual({b: '2'});
  });

  it('edits a list of groups', () => {
    const seen = mount({initial: '', shape: 'list'});
    fireEvent.click(screen.getByRole('button', {name: 'Add item'}));
    fireEvent.click(screen.getByRole('button', {name: 'Add entry'}));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'id'}});
    fireEvent.change(screen.getByLabelText('Value'), {target: {value: 'in'}});
    expect(JSON.parse(seen[seen.length - 1])).toEqual([{id: 'in'}]);
  });

  it('reports an emptied optional reference as blank', () => {
    const seen = mount({initial: '{"id":"x"}', blankWhenEmpty: true});
    fireEvent.click(screen.getByRole('button', {name: 'Remove'}));
    expect(seen[seen.length - 1]).toBe('');
  });

  it('starts empty when the value cannot be read', () => {
    mount({initial: '{not json'});
    expect(screen.queryByLabelText('Name')).toBeNull();
    expect(screen.getByRole('button', {name: 'Add entry'})).toBeVisible();
  });
});
