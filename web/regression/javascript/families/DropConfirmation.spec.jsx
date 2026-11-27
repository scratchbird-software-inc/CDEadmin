/*
 * A drop asks for the object's name. The Firebird table drop dialog showed "Confirmation is required" with no
 * control to give one, because the provider lists no native form for the kind; no table could be dropped.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import Theme from 'sources/Theme';
import {OperationDialog} from '../../../pgadmin/static/js/cdeadmin_ui/objects';

it('a typed-name drop with no provider fields still offers the name box and runs after it matches', async () => {
  const plan = jest.fn(async () => ({plan_id: 'p', plan_digest: 'd', state: 'ready', execution_available: true,
    statements: ['DROP TABLE "T"']}));
  const apply = jest.fn(async () => ({provider_result: {ok: true}}));
  const operation = {operation_id: 'drop', resource_kind: 'table', title: 'Drop Table', tier: 2,
    confirmation: 'typed_name', fields: []};
  render(<Theme><OperationDialog open operation={operation} targetName="T" plan={plan} apply={apply}
    onClose={() => {}} onApplied={() => {}} /></Theme>);
  const box = screen.getByLabelText(/Type T to confirm/);
  fireEvent.change(box, {target: {value: 'T'}});
  fireEvent.click(screen.getByRole('button', {name: 'Preview'}));
  await waitFor(() => expect(plan).toHaveBeenCalled());
  expect(plan.mock.calls[0][0].draft.confirmation).toBe('T');
});
