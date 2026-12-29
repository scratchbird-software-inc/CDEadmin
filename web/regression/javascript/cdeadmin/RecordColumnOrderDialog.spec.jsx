/*
 * RecordColumnOrderDialog (ColumnOrderDialog): choose which columns or form fields show and in what order. It changes nothing itself; Apply hands the
 * order and the visible names to the caller.
 */
import {fireEvent, render, screen} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import ColumnOrderDialog from 'sources/cdeadmin_ui/surfaces/RecordColumnOrderDialog';

const Dialog = withTheme(ColumnOrderDialog);
const COLUMNS = [{name: 'id'}, {name: 'name'}, {name: 'total'}];
const base = {open: true, scope: 'grid', allColumns: COLUMNS, columnLabels: {total: 'Order total'}, onClose: jest.fn(), onApply: jest.fn()};

describe('RecordColumnOrderDialog', () => {
  it('lists the columns with their labels, moves one down and applies the new order with the checked columns', () => {
    const onApply = jest.fn();
    render(<Dialog {...base} onApply={onApply} visibleNames={['id', 'total']} orderNames={['total', 'id']} />);
    expect(screen.getByText('Grid Columns & Field Order')).toBeInTheDocument();
    // total, id, then the column the saved order does not know (name) follows.
    expect(screen.getAllByRole('checkbox').map((c) => c.checked)).toEqual([true, true, false]);
    fireEvent.click(screen.getByRole('button', {name: 'Move Order total down'}));
    fireEvent.click(screen.getByRole('button', {name: 'Apply'}));
    expect(onApply).toHaveBeenCalledWith(['id', 'total', 'name'], ['id', 'total']);
  });

  it('uses the form title for the form scope, disables the end arrows and resets to the original order', () => {
    const onApply = jest.fn();
    render(<Dialog {...base} scope="form" onApply={onApply} orderNames={['total']} />);
    expect(screen.getByText('Mini-Form / Single-Form Fields & Order')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Move Order total up'})).toBeDisabled();
    expect(screen.getByRole('button', {name: 'Move name down'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Reset Order'}));
    fireEvent.click(screen.getByRole('button', {name: 'Apply'}));
    expect(onApply).toHaveBeenCalledWith(['id', 'name', 'total'], ['id', 'name', 'total']);
  });

  it('never applies an empty visible set: with every column unchecked the first column stays', () => {
    const onApply = jest.fn();
    render(<Dialog {...base} onApply={onApply} />);
    screen.getAllByRole('checkbox').forEach((box) => fireEvent.click(box));
    fireEvent.click(screen.getByRole('button', {name: 'Apply'}));
    expect(onApply).toHaveBeenCalledWith(['id', 'name', 'total'], ['id']);
  });
});
