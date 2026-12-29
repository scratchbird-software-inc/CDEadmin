/*
 * The report SignOffPanel and SegmentsEditor (docs/REPORTING.md RP-D11, RP-D18, RP-TPL-01). The host decides who may sign and which fields exist
 * (tools/tests/test_report_*.py); these tests check what the person sees and which calls the components make.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SignOffPanel from 'sources/cdeadmin_ui/modules/reporting/SignOffPanel';
import SegmentsEditor from 'sources/cdeadmin_ui/modules/reporting/SegmentsEditor';

const SignOff = withTheme(SignOffPanel);
const Segments = withTheme(SegmentsEditor);

describe('SignOffPanel', () => {
  const run = jest.fn((action) => Promise.resolve(action()));
  const makeClient = () => ({sign: jest.fn().mockResolvedValue({}), addApprover: jest.fn().mockResolvedValue({})});
  const report = (over = {}) => ({id: 'r1', revision: 4, status: 'PENDING',
    signoff: [{name: 'Ann', role: 'Head', state: 'approved', at: '2026-12-06'}, {name: 'Bo', role: '', state: 'changes', note: 'fix totals'}, {name: 'Cy', role: 'Lead', state: 'pending'}], ...over});

  it('lists the approvers with their decision and signs with the report revision and the note', async () => {
    const client = makeClient();
    render(<SignOff client={client} report={report()} busy={false} run={run} />);
    expect(screen.getByText('Ann, Head: approved 2026-12-06')).toBeInTheDocument();
    expect(screen.getByText('Bo: asked for changes: fix totals')).toBeInTheDocument();
    expect(screen.getByText('Cy, Lead: waiting')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Ask for changes'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Note (needed to ask for changes)'), {target: {value: 'looks right'}});
    fireEvent.click(screen.getByRole('button', {name: 'Approve'}));
    await waitFor(() => expect(client.sign).toHaveBeenCalledWith('r1', 4, 'approve', 'looks right'));
    fireEvent.click(screen.getByRole('button', {name: 'Ask for changes'}));
    await waitFor(() => expect(client.sign).toHaveBeenCalledWith('r1', 4, 'changes', 'looks right'));
  });

  it('adds an approver to a work-in-progress report and clears the fields after the host accepts it', async () => {
    const client = makeClient();
    render(<SignOff client={client} report={report({status: 'WIP', signoff: []})} busy={false} run={run} />);
    expect(screen.getByText('No approver is named, so this report needs no sign-off.')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Approve'})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Add approver'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Add an approver'), {target: {value: ' Dee '}});
    fireEvent.change(screen.getByLabelText('Role'), {target: {value: 'Auditor'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add approver'}));
    await waitFor(() => expect(client.addApprover).toHaveBeenCalledWith('r1', 4, 'Dee', 'Auditor'));
    await waitFor(() => expect(screen.getByLabelText('Add an approver')).toHaveValue(''));
  });

  it('shows nothing for an approved report that has no sign-off entries', () => {
    const {container} = render(<SignOff client={makeClient()} report={report({status: 'APPROVED', signoff: []})} busy={false} run={run} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe('SegmentsEditor', () => {
  const template = {parameters: [{key: 'region', label: 'Region'}]};

  it('shows text pieces and field pieces, and reports an edited text piece with the bold flag', () => {
    const onChange = jest.fn();
    const value = [{text: 'Estate for '}, {field: 'meta:title'}];
    render(<Segments label="Heading" template={template} value={value} onChange={onChange} />);
    expect(screen.getByRole('group', {name: 'Heading'})).toBeInTheDocument();
    expect(screen.getByLabelText('Heading: text 1')).toHaveValue('Estate for ');
    expect(screen.getByRole('combobox', {name: 'Heading: field 2'})).toHaveTextContent('Report title');
    fireEvent.click(screen.getByLabelText('Heading: bold 1'));
    expect(onChange).toHaveBeenLastCalledWith([{text: 'Estate for ', bold: true}, {field: 'meta:title'}]);
    fireEvent.change(screen.getByLabelText('Heading: text 1'), {target: {value: 'Fleet for '}});
    expect(onChange).toHaveBeenLastCalledWith([{text: 'Fleet for '}, {field: 'meta:title'}]);
  });

  it('adds a text piece, adds the first field choice (a parameter) and removes a piece', () => {
    const onChange = jest.fn();
    render(<Segments label="Footer" template={template} value={[{text: 'a'}]} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText('Footer: add text'));
    expect(onChange).toHaveBeenLastCalledWith([{text: 'a'}, {text: ''}]);
    fireEvent.click(screen.getByLabelText('Footer: add field'));
    expect(onChange).toHaveBeenLastCalledWith([{text: 'a'}, {field: 'param:region'}]);
    fireEvent.click(screen.getByLabelText('Footer: remove piece 1'));
    expect(onChange).toHaveBeenLastCalledWith([]);
  });

  it('renders an empty row with only the add buttons when there is no value', () => {
    render(<Segments label="Empty" template={template} onChange={jest.fn()} />);
    expect(screen.queryByLabelText('Empty: text 1')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Empty: add text')).toBeInTheDocument();
  });
});
