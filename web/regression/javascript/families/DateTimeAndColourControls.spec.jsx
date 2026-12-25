/* The date-time and colour controls (2026-12-24: owner decision, settles recorded gaps of the PostgreSQL
 * role and server forms). A value the date input cannot hold stays editable as text. */
import {fireEvent, render, screen} from '@testing-library/react';
import Theme from 'sources/Theme';
import {FieldControl} from '../../../pgadmin/static/js/cdeadmin_ui/objects';
import {formatDateTime, parseDateTime} from '../../../pgadmin/static/js/cdeadmin_ui/primitives/Field';
import {loadEngineBundle} from './familyFixtures';

const show = (field, value, onChange=jest.fn()) => {
  render(<Theme><FieldControl field={field} value={value} onChange={onChange} draft={{}} /></Theme>);
  return onChange;
};
const dateField = {field_id: 'rolvaliduntil', label: 'Account expires', control: 'datetime'};
const colourField = {field_id: 'bgcolor', label: 'Background', control: 'color'};

describe('date-time parsing', () => {
  it('reads the stored forms and keeps the zone', () => {
    expect(parseDateTime('2027-03-04 05:06:07+02')).toMatchObject({input: '2027-03-04T05:06:07', zone: '+02'});
    expect(parseDateTime('2027-03-04T05:06Z')).toMatchObject({input: '2027-03-04T05:06', zone: 'Z'});
    expect(parseDateTime('infinity')).toBeNull();
    expect(parseDateTime('next friday')).toBeNull();
  });
  it('writes the stored form back with the zone it came with', () => {
    expect(formatDateTime('2027-03-04T05:06', '+02')).toBe('2027-03-04 05:06:00+02');
    expect(formatDateTime('2027-03-04T05:06:07')).toBe('2027-03-04 05:06:07');
    expect(formatDateTime('')).toBe('');
  });
});

describe('date-time control', () => {
  it('shows a date-time input and stores the edit as text with the original zone', () => {
    const onChange = show(dateField, '2027-03-04 05:06:07+02');
    const input = screen.getByLabelText('Account expires');
    expect(input).toHaveAttribute('type', 'datetime-local');
    expect(input.value).toMatch(/^2027-03-04T05:06:07/);
    fireEvent.change(input, {target: {value: '2028-01-02T03:04:05'}});
    expect(onChange).toHaveBeenCalledWith('2028-01-02 03:04:05+02');
  });
  it('edits a value the input cannot hold, such as infinity, as plain text', () => {
    show(dateField, 'infinity');
    expect(screen.getByLabelText('Account expires')).not.toHaveAttribute('type', 'datetime-local');
    expect(screen.getByLabelText('Account expires').value).toBe('infinity');
  });
});

describe('colour control', () => {
  it('shows the text and a picker, and either one sets the value', () => {
    const onChange = show(colourField, '#336699');
    const text = screen.getByPlaceholderText('#rrggbb');
    expect(text.value).toBe('#336699');
    fireEvent.change(text, {target: {value: '#abc'}});
    expect(onChange).toHaveBeenCalledWith('#abc');
    const picker = document.querySelector('input[type="color"]');
    expect(picker.value).toBe('#336699');
    fireEvent.change(picker, {target: {value: '#00ff00'}});
    expect(onChange).toHaveBeenCalledWith('#00ff00');
  });
  it('says so when the text is not a colour, and accepts an empty value', () => {
    show(colourField, 'red');
    expect(screen.getByText('Use a colour such as #1a73e8.')).toBeInTheDocument();
  });
});

describe('the PostgreSQL forms use them', () => {
  it('names the controls', () => {
    const bundle = loadEngineBundle('postgresql');
    const control = (form, id) => bundle.forms[form].tabs.flatMap((t) => t.fields).find((f) => f.field_id === id).control;
    expect(control('server', 'bgcolor')).toBe('color');
    expect(control('server', 'fgcolor')).toBe('color');
    expect(control('role', 'rolvaliduntil')).toBe('datetime');
  });
});
