/*
 * The report screens (docs/REPORTING.md phases 3 to 6): the reports tab, the editor with its marks, conflicts, sign-off, the send review and the schedules tab. The host
 * enforces every rule (tools/tests/test_report_*.py); these tests check what the person sees and which calls the screens make.
 */
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import ReportEditor from 'sources/cdeadmin_ui/modules/reporting/ReportEditor';
import ReportsTab from 'sources/cdeadmin_ui/modules/reporting/ReportsTab';
import SchedulesTab from 'sources/cdeadmin_ui/modules/reporting/SchedulesTab';
import StandardTemplates from 'sources/cdeadmin_ui/modules/reporting/StandardTemplates';
import ReportingSurface from 'sources/cdeadmin_ui/modules/reporting/ReportingSurface';
import {reportSelection} from 'sources/cdeadmin_ui/modules/reporting/reportSelection';
import {reportCommands} from 'sources/cdeadmin_ui/modules/reporting/reportCommands';
import {partMark, partText, editContent, splitAddresses} from 'sources/cdeadmin_ui/modules/reporting/reportModel';

const part = (over) => ({key: 'p', block_id: 'b', kind: 'paragraph', origin: 'generated', sensitive: false, generated: {runs: [{text: 'Hello'}]}, edited: null, source: null, as_of: null, conflict: null, ...over});
const makeReport = (over = {}) => ({
  id: 'r1', name: 'Estate, 2026-12-06', status: 'DRAFT', version: 1, revision: 4, as_of: '2026-12-06 09:00 UTC', mixed: true, conflicts: 0, unfilled_prompts: 1, owner_id: 7, can_send: true, can_sign: true,
  signoff: [{name: 'Ann', role: 'Head', state: 'pending'}], approvals: {done: 0, total: 1},
  parts: [
    part({key: 'a', kind: 'heading', generated: {level: 1, text: 'Estate'}}),
    part({key: 'b', generated: {runs: [{text: 'Generated words'}]}, source: 'Assets: Server', as_of: '2026-12-06T09:00:00Z'}),
    part({key: 'c', generated: {runs: [{text: 'Old words'}]}, edited: {runs: [{text: 'My words'}]}}),
    part({key: 'd', origin: 'written', block_id: null, generated: null, edited: {runs: [{text: 'I wrote this'}]}}),
    part({key: 'e', kind: 'prompt', generated: {label: 'Impact', guidance: 'Who was affected?', needed_to_send: true}, edited: null}),
    part({key: 'f', kind: 'gap', generated: {text: 'This data is not available: no data'}}),
    part({key: 'g', kind: 'table', generated: {columns: ['Host'], rows: [['db-1']], caption: 'Hosts'}}),
  ], ...over,
});

const makeClient = (report = makeReport(), over = {}) => ({
  report: jest.fn().mockResolvedValue(report),
  editPart: jest.fn().mockResolvedValue(report),
  regenerate: jest.fn().mockResolvedValue(report),
  renameReport: jest.fn().mockResolvedValue({...report, name: 'New', revision: 5}),
  setReportStatus: jest.fn().mockResolvedValue({...report, status: 'PENDING', revision: 5}),
  addApprover: jest.fn().mockResolvedValue({...report, revision: 5}),
  sign: jest.fn().mockResolvedValue(report),
  downloadUrl: (id, f) => `/cdeadmin/reports/items/${id}/download/${f}`,
  delivery: jest.fn().mockResolvedValue({email: {enabled: true, profiles: [{profile_id: 'mail'}], reason: null}, folder: {enabled: false, reason: 'Saving to a folder is switched off on this server (CDEADMIN_REPORT_FOLDER_ENABLED).'},
    groups: [{name: 'Mgmt', addresses: ['a@example.test']}], schedules: {send_after_signoff: {available: false, reason: 'off'}}}),
  sends: jest.fn().mockResolvedValue({items: []}),
  sendPreview: jest.fn().mockResolvedValue({ok: true, problems: [], subject: 'Estate', files: [{filename: 'Estate-v1.pdf', bytes: 2048}], digest: 'dg', sensitive: [], gaps: 1,
    recipients: {to: [{address: 'ann@example.test', ok: true}], cc: [{address: 'x@bad.test', ok: false, reason: 'The domain bad.test is not an approved recipient domain.'}], bcc: []}}),
  send: jest.fn().mockResolvedValue({id: 's1', outcome: 'delivered'}),
  confirmSend: jest.fn().mockResolvedValue({}),
  ...over,
});
const Editor = withTheme(ReportEditor);
async function openEditor(client) {
  render(<Editor client={client} reportId="r1" onChanged={() => {}} onClose={() => {}} />);
  await screen.findByTestId('report-editor');
  await screen.findByLabelText('Report parts');
}

describe('reportModel', () => {
  it('marks text as generated, edited or written and reads and builds edit content', () => {
    expect(partMark(part({}))).toBe('generated');
    expect(partMark(part({edited: {runs: [{text: 'x'}]}}))).toBe('edited');
    expect(partMark(part({origin: 'written'}))).toBe('written');
    expect(partText(part({edited: {runs: [{text: 'a'}, {text: 'b'}]}}))).toBe('ab');
    expect(editContent(part({}), 'T')).toEqual({runs: [{text: 'T'}]});
    expect(editContent(part({kind: 'prompt'}), 'T')).toEqual({text: 'T'});
    expect(splitAddresses('a@x.test, b@y.test;  c@z.test')).toEqual(['a@x.test', 'b@y.test', 'c@z.test']);
  });
});

describe('ReportEditor', () => {
  it('shows each part with its mark in words, its source and the time of its data', async () => {
    await openEditor(makeClient());
    expect(screen.getByLabelText('Report status')).toHaveTextContent('Draft · version 1 · revision 4 · data as of 2026-12-06 09:00 UTC · Part generated, part edited');
    expect(screen.getByRole('listitem', {name: 'Part 2, Generated'})).toHaveTextContent('Source: Assets: Server');
    expect(screen.getByRole('listitem', {name: 'Part 3, Edited by you'})).toHaveTextContent('My words');
    expect(screen.getByRole('listitem', {name: 'Part 4, Written by you'})).toHaveTextContent('I wrote this');
    expect(screen.getByRole('listitem', {name: 'Part 5, Generated'})).toHaveTextContent('needed before sending');
    expect(screen.getByRole('listitem', {name: 'Part 6, Generated'})).toHaveTextContent('This data is not available');
    expect(screen.getByRole('table', {name: 'Hosts'})).toHaveTextContent('db-1');
  });

  it('edits a paragraph in place with the revision read, and an answer to a prompt', async () => {
    const client = makeClient();
    await openEditor(client);
    fireEvent.click(screen.getByRole('button', {name: 'Edit part 2'}));
    fireEvent.change(screen.getByLabelText('Text of part 2'), {target: {value: 'Changed'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save text'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'edit', {key: 'b', content: {runs: [{text: 'Changed'}]}}));
    fireEvent.click(screen.getByRole('button', {name: 'Edit part 5'}));
    fireEvent.change(screen.getByLabelText('Text of part 5'), {target: {value: 'Forty minutes'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save text'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'edit', {key: 'e', content: {text: 'Forty minutes'}}));
  });

  it('puts an edit back, refreshes one part, regenerates all, and removes or moves a written part', async () => {
    const client = makeClient();
    await openEditor(client);
    fireEvent.click(screen.getByRole('button', {name: 'Put part 3 back as generated'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'revert', {key: 'c'}));
    fireEvent.click(screen.getByRole('button', {name: 'Refresh part 2'}));
    await waitFor(() => expect(client.regenerate).toHaveBeenCalledWith('r1', 4, ['b']));
    fireEvent.click(screen.getByRole('button', {name: 'Regenerate from current data'}));
    await waitFor(() => expect(client.regenerate).toHaveBeenCalledWith('r1', 4));
    fireEvent.click(screen.getByRole('button', {name: 'Remove part 4'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'remove', {key: 'd'}));
    fireEvent.click(screen.getByRole('button', {name: 'Move part 4 up'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'move', {key: 'd', delta: -1}));
    fireEvent.click(screen.getByRole('button', {name: 'Add a heading'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'add', expect.objectContaining({kind: 'heading', after: 'g'})));
  });

  it('puts a conflict to the person with three choices and nothing merges by itself', async () => {
    const conflicted = makeReport({conflicts: 1, parts: [part({key: 'c', generated: {runs: [{text: 'New words'}]}, edited: {runs: [{text: 'My words'}]}, conflict: {mine: {runs: [{text: 'My words'}]}, new: {runs: [{text: 'New words'}]}}})]});
    const client = makeClient(conflicted);
    await openEditor(client);
    expect(screen.getByRole('alert')).toHaveTextContent('1 part(s) have a conflict');
    const group = screen.getByRole('group', {name: 'Conflict in part 1'});
    expect(group).toHaveTextContent('Yours: My words');
    expect(group).toHaveTextContent('New: New words');
    fireEvent.click(within(group).getByRole('button', {name: 'Show both'}));
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'resolve', {key: 'c', choice: 'show_both'}));
  });

  it('offers only what the status allows: a pending report is not edited, an approved one says editing starts the next version', async () => {
    await openEditor(makeClient(makeReport({status: 'PENDING'})));
    expect(screen.queryByRole('button', {name: 'Edit part 2'})).toBeNull();
    expect(screen.queryByRole('button', {name: 'Regenerate from current data'})).toBeNull();
    expect(screen.getByText(/waiting for sign-off/)).toBeInTheDocument();
  });

  it('says editing an approved report starts the next version', async () => {
    await openEditor(makeClient(makeReport({status: 'APPROVED', signoff: [{name: 'Ann', role: 'Head', state: 'approved', at: '2026-12-06'}]})));
    expect(screen.getByText(/Editing it starts the next version/)).toBeInTheDocument();
  });

  it('moves a draft to sign-off, and an approver approves or asks for changes only with a note', async () => {
    const client = makeClient();
    await openEditor(client);
    fireEvent.click(screen.getByRole('button', {name: 'Send for sign-off'}));
    await waitFor(() => expect(client.setReportStatus).toHaveBeenCalledWith('r1', 4, 'PENDING'));
  });

  it('shows the approvers and signs when the report is pending', async () => {
    const client = makeClient(makeReport({status: 'PENDING'}));
    await openEditor(client);
    const panel = screen.getByRole('region', {name: 'Sign-off'});
    expect(within(panel).getByLabelText('Approvers')).toHaveTextContent('Ann, Head: waiting');
    expect(within(panel).getByRole('button', {name: 'Ask for changes'})).toBeDisabled();
    fireEvent.change(within(panel).getByLabelText('Note (needed to ask for changes)'), {target: {value: 'Fix the table'}});
    fireEvent.click(within(panel).getByRole('button', {name: 'Ask for changes'}));
    await waitFor(() => expect(client.sign).toHaveBeenCalledWith('r1', 4, 'changes', 'Fix the table'));
    fireEvent.click(within(panel).getByRole('button', {name: 'Approve'}));
    await waitFor(() => expect(client.sign).toHaveBeenCalledWith('r1', 4, 'approve', 'Fix the table'));
  });

  it('shows a refusal from the host as it is', async () => {
    const client = makeClient(makeReport(), {editPart: jest.fn().mockRejectedValue({response: {status: 409, data: {errormsg: 'This report changed since you read it (now revision 9).'}}})});
    await openEditor(client);
    fireEvent.click(screen.getByRole('button', {name: 'Remove part 4'}));
    expect(await screen.findByText('This report changed since you read it (now revision 9).')).toBeInTheDocument();
  });
});

describe('SendPanel through the editor', () => {
  it('reviews before sending, lists a blocked recipient with its reason, and sends the reviewed digest with a request key', async () => {
    const client = makeClient();
    await openEditor(client);
    const panel = await screen.findByRole('region', {name: 'Send'});
    await within(panel).findByText('Saved groups: Mgmt');
    fireEvent.change(within(panel).getByLabelText('To'), {target: {value: 'ann@example.test'}});
    fireEvent.change(within(panel).getByLabelText('Cc'), {target: {value: 'x@bad.test'}});
    fireEvent.click(within(panel).getByRole('button', {name: 'Review what would be sent'}));
    const review = await within(panel).findByRole('group', {name: 'Send review'});
    expect(review).toHaveTextContent('Ready to send');
    expect(review).toHaveTextContent('x@bad.test (blocked: The domain bad.test is not an approved recipient domain.)');
    expect(review).toHaveTextContent('Estate-v1.pdf, 2048 bytes');
    expect(client.send).not.toHaveBeenCalled();
    fireEvent.click(within(review).getByRole('button', {name: 'Send now'}));
    await waitFor(() => expect(client.send).toHaveBeenCalledTimes(1));
    const sent = client.send.mock.calls[0][1];
    expect(sent).toEqual(expect.objectContaining({channel: 'email', digest: 'dg', formats: ['pdf'], to: ['ann@example.test'], cc: ['x@bad.test'], profile_id: 'mail'}));
    expect(sent.request_key).toMatch(/^send-/);
  });

  it('changing anything after the review withdraws the review so the person must review again', async () => {
    await openEditor(makeClient());
    const panel = await screen.findByRole('region', {name: 'Send'});
    await within(panel).findByText('Saved groups: Mgmt');
    fireEvent.click(within(panel).getByRole('button', {name: 'Review what would be sent'}));
    await within(panel).findByRole('group', {name: 'Send review'});
    fireEvent.change(within(panel).getByLabelText('To'), {target: {value: 'other@example.test'}});
    expect(within(panel).queryByRole('group', {name: 'Send review'})).toBeNull();
  });

  it('shows an unknown outcome with a choice to confirm, and never a retry', async () => {
    const client = makeClient(makeReport(), {sends: jest.fn().mockResolvedValue({items: [{id: 's9', sent_at: '2026-12-06T10:00:00Z', channel: 'email', report_version: 1, outcome: 'outcome_unknown'}]})});
    await openEditor(client);
    const log = await screen.findByLabelText('Send log');
    expect(log).toHaveTextContent('Outcome unknown: check, then confirm');
    expect(screen.queryByRole('button', {name: /retry|resend/i})).toBeNull();
    fireEvent.click(within(log).getByRole('button', {name: 'Confirm it was not delivered'}));
    await waitFor(() => expect(client.confirmSend).toHaveBeenCalledWith('s9', false));
  });

  it('says when outward folder delivery is switched off', async () => {
    await openEditor(makeClient());
    const panel = await screen.findByRole('region', {name: 'Send'});
    await within(panel).findByText('Saved groups: Mgmt');
    fireEvent.mouseDown(within(panel).getByRole('combobox', {name: 'How'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Save to a folder'}));
    expect(await within(panel).findByText(/Saving to a folder is switched off/)).toBeInTheDocument();
  });
});

describe('ReportsTab', () => {
  const Tab = withTheme(ReportsTab);
  it('asks for the template parameters, makes the report and opens it', async () => {
    reportSelection.reset();
    const client = {
      reports: jest.fn().mockResolvedValue({items: [{id: 'r1', name: 'Estate', status: 'DRAFT', version: 1, as_of: '2026-12-06', approvals: {done: 1, total: 2}, mixed: true, conflicts: 0, unfilled_prompts: 2}]}),
      get: jest.fn().mockResolvedValue({template: {parameters: [{key: 'period', label: 'Period', type: 'period', required: true}]}}),
      generate: jest.fn().mockResolvedValue({id: 'r9'}),
    };
    render(<Tab client={client} templates={[{id: 't1', name: 'Estate summary', status: 'APPROVED'}]} onChanged={() => {}} />);
    expect(await screen.findByRole('table', {name: 'Reports'})).toHaveTextContent('1 of 2');
    expect(screen.getByRole('table', {name: 'Reports'})).toHaveTextContent('edited, 2 to fill');
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Template'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Estate summary (Approved)'}));
    fireEvent.change(await screen.findByLabelText('Period (required)'), {target: {value: '2026-11-30 to 2026-12-06'}});
    fireEvent.click(screen.getByRole('button', {name: 'Make the report'}));
    await waitFor(() => expect(client.generate).toHaveBeenCalledWith('t1', {period: '2026-11-30 to 2026-12-06'}));
    await waitFor(() => expect(reportSelection.get().reportId).toBe('r9'));
  });
});

describe('StandardTemplates', () => {
  const Std = withTheme(StandardTemplates);
  it('lists the standard templates and copies one only for someone who may design templates', async () => {
    reportSelection.reset();
    const client = {standard: jest.fn().mockResolvedValue({items: [{key: 'incident', name: 'Incident report', description: 'What happened.', version: 1, classification: 'Confidential'}]}),
      copyStandard: jest.fn().mockResolvedValue({id: 't7'})};
    const {rerender} = render(<Std client={client} can={false} onChanged={() => {}} />);
    expect(await screen.findByText(/Incident report/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Copy Incident report'})).toBeNull();
    rerender(<Std client={client} can onChanged={() => {}} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Copy Incident report'}));
    await waitFor(() => expect(client.copyStandard).toHaveBeenCalledWith('incident', undefined));
    await waitFor(() => expect(reportSelection.get().templateId).toBe('t7'));
  });
});

describe('SchedulesTab', () => {
  const Sched = withTheme(SchedulesTab);
  const base = (over = {}) => ({
    schedules: jest.fn().mockResolvedValue({items: [{id: 's1', name: 'Monday', owner_id: 7, enabled: true, kind: 'schedule', revision: 2, next_run_at: '2026-12-07T07:00:00Z', last_run_at: null, last_outcome: null,
      definition: {cron: '0 7 * * 1', time_zone: 'UTC'}}], options: {events: ['incident_resolved'], relative_periods: ['last_week', 'yesterday'], send_after_signoff: {available: false, reason: 'Automatic outward delivery is switched off on this server.'}},
    stale: [{id: 'x', name: 'Old, scheduled', created_at: '2026-08-01'}], you: 7}),
    delivery: jest.fn().mockResolvedValue({groups: [{name: 'Mgmt', addresses: ['a@example.test']}]}),
    runSchedule: jest.fn().mockResolvedValue({}), updateSchedule: jest.fn().mockResolvedValue({}), removeSchedule: jest.fn().mockResolvedValue({}),
    createSchedule: jest.fn().mockResolvedValue({}), get: jest.fn().mockResolvedValue({template: {parameters: [{key: 'period', type: 'period'}]}}),
    saveGroup: jest.fn().mockResolvedValue({}), removeGroup: jest.fn().mockResolvedValue({}), ...over,
  });
  it('says a schedule never sends, lists schedules and old drafts, and acts on the person\'s own', async () => {
    const client = base();
    render(<Sched client={client} templates={[{id: 't1', name: 'Estate'}]} />);
    expect(await screen.findByText(/It never sends by itself\. Automatic outward delivery is switched off/)).toBeInTheDocument();
    expect(screen.getByRole('table', {name: 'Schedules'})).toHaveTextContent('Cron 0 7 * * 1 (UTC)');
    expect(screen.getByLabelText('Drafts nobody reviewed')).toHaveTextContent('Old, scheduled');
    fireEvent.click(screen.getByRole('button', {name: 'Run Monday now'}));
    await waitFor(() => expect(client.runSchedule).toHaveBeenCalledWith('s1'));
    fireEvent.click(screen.getByRole('button', {name: 'Turn off Monday'}));
    await waitFor(() => expect(client.updateSchedule).toHaveBeenCalledWith('s1', 2, {enabled: false}));
    fireEvent.click(screen.getByRole('button', {name: 'Delete Monday'}));
    await waitFor(() => expect(client.removeSchedule).toHaveBeenCalledWith('s1', 2));
  });

  it('enables Run now, Pause and Delete on the icon bar once a schedule row is chosen', async () => {
    const client = base();
    render(<Sched client={client} templates={[{id: 't1', name: 'Estate'}]} />);
    const table = await screen.findByRole('table', {name: 'Schedules'});
    expect(reportCommands.has('schedule.run')).toBe(false);
    fireEvent.click(within(table).getByText('Monday'));
    expect(reportCommands.has('schedule.run')).toBe(true);
    await act(async () => { reportCommands.run('schedule.pause'); });
    await waitFor(() => expect(client.updateSchedule).toHaveBeenCalledWith('s1', 2, {enabled: false}));
    await act(async () => { reportCommands.run('schedule.run'); });
    await waitFor(() => expect(client.runSchedule).toHaveBeenCalledWith('s1'));
    await act(async () => { reportCommands.run('schedule.delete'); });
    await waitFor(() => expect(client.removeSchedule).toHaveBeenCalledWith('s1', 2));
  });

  it('creates a schedule with the relative period and saves and deletes a group', async () => {
    const client = base();
    render(<Sched client={client} templates={[{id: 't1', name: 'Estate'}]} />);
    await screen.findByRole('table', {name: 'Schedules'});
    fireEvent.change(screen.getByLabelText('Schedule name'), {target: {value: 'Weekly'}});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Template'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Estate'}));
    fireEvent.click(screen.getByRole('button', {name: 'Create schedule'}));
    await waitFor(() => expect(client.createSchedule).toHaveBeenCalledWith('Weekly', 't1', {kind: 'schedule', cron: '0 7 * * 1', time_zone: 'UTC', parameters: {period: {relative: 'last_week'}}}));
    fireEvent.change(screen.getByLabelText('Group name'), {target: {value: 'Board'}});
    fireEvent.change(screen.getByLabelText('Addresses'), {target: {value: 'b@example.test, c@example.test'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save group'}));
    await waitFor(() => expect(client.saveGroup).toHaveBeenCalledWith('Board', ['b@example.test', 'c@example.test']));
    fireEvent.click(screen.getByRole('button', {name: 'Delete group Mgmt'}));
    await waitFor(() => expect(client.removeGroup).toHaveBeenCalledWith('Mgmt'));
  });
});

describe('ReportingSurface tabs', () => {
  it('has Home first, then Templates, Reports and Schedules', async () => {
    reportSelection.reset();
    const Surface = withTheme(ReportingSurface);
    const client = {list: jest.fn().mockResolvedValue({items: [], can_edit: true}), catalog: jest.fn().mockResolvedValue({}), standard: jest.fn().mockResolvedValue({items: []}),
      reports: jest.fn().mockResolvedValue({items: []}), schedules: jest.fn().mockResolvedValue({items: [], options: {events: [], relative_periods: [], send_after_signoff: {available: true}}, stale: [], you: 7}),
      delivery: jest.fn().mockResolvedValue({groups: []})};
    render(<Surface client={client} />);
    await screen.findByTestId('reporting-surface');
    expect(screen.queryAllByRole('tab')).toHaveLength(0);                                    // navigation is in the tabbed icon bar
    expect(reportSelection.get().tab).toBe('home');
    act(() => reportSelection.set({tab: 'reports'}));
    expect(await screen.findByTestId('reports-tab')).toBeInTheDocument();
    act(() => reportSelection.set({tab: 'schedules'}));
    expect(await screen.findByTestId('schedules-tab')).toBeInTheDocument();
  });
});

describe('Standard update, Git and approved recipients', () => {
  const {StandardUpdate, TemplateGit} = require('sources/cdeadmin_ui/modules/reporting/TemplateExtras');
  const Update = withTheme(StandardUpdate);
  const Git = withTheme(TemplateGit);

  it('shows nothing when no newer standard version exists, and a block-by-block choice when one does', async () => {
    const none = {updatePlan: jest.fn().mockResolvedValue({available: false})};
    const {container, unmount} = render(<Update client={none} templateId="t1" can onChanged={() => {}} />);
    await waitFor(() => expect(none.updatePlan).toHaveBeenCalled());
    expect(container.textContent).toBe('');
    unmount();
    const client = {
      updatePlan: jest.fn().mockResolvedValue({available: true, from_version: 1, to_version: 2, blocks: [
        {id: 'title', type: 'heading', status: 'changed_by_standard'}, {id: 'licences', type: 'table', status: 'both_changed'}, {id: 'x', type: 'text', status: 'unchanged'}]}),
      get: jest.fn().mockResolvedValue({revision: 6}), applyUpdate: jest.fn().mockResolvedValue({}),
    };
    const changed = jest.fn();
    render(<Update client={client} templateId="t1" can onChanged={changed} />);
    expect(await screen.findByText(/A newer standard version is available \(version 1 to 2\)/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Compare block by block'}));
    expect(screen.getByLabelText('Differences')).not.toHaveTextContent('x');
    expect(screen.getByRole('button', {name: 'Apply my choices'})).toBeDisabled();
    expect(screen.getByRole('status')).toHaveTextContent('Choose for 1 block(s)');
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Choice for licences'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Show both'}));
    fireEvent.click(screen.getByRole('button', {name: 'Apply my choices'}));
    await waitFor(() => expect(client.applyUpdate).toHaveBeenCalledWith('t1', {licences: 'show_both'}, 6));
    expect(changed).toHaveBeenCalled();
  });

  it('saves a template to Git, lists commits and brings one back as a new template', async () => {
    reportSelection.reset();
    const client = {gitHistory: jest.fn().mockResolvedValue({items: [{commit: 'abcdef1234', at: '2026-12-06', subject: 'Template Estate (WIP, version 1)', author: 'dalton'}]}),
      gitSave: jest.fn().mockResolvedValue({state: 'committed'}), gitLoad: jest.fn().mockResolvedValue({id: 't9'})};
    render(<Git client={client} templateId="t1" can onChanged={() => {}} />);
    expect(await screen.findByLabelText('Commits')).toHaveTextContent('Template Estate (WIP, version 1) (dalton)');
    fireEvent.click(screen.getByRole('button', {name: 'Save this template to Git'}));
    await waitFor(() => expect(client.gitSave).toHaveBeenCalledWith('t1'));
    expect(await screen.findByText('Saved to Git.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Bring back abcdef1 as a new template'}));
    await waitFor(() => expect(client.gitLoad).toHaveBeenCalledWith('t1', 'abcdef1234', undefined));
    await waitFor(() => expect(reportSelection.get().templateId).toBe('t9'));
  });

  it('manages approved recipients only with the permission and offers send-after-sign-off only when it is on', async () => {
    const Sched = withTheme(SchedulesTab);
    const client = {
      schedules: jest.fn().mockResolvedValue({items: [], options: {events: [], relative_periods: ['last_week'], send_after_signoff: {available: true}}, stale: [], you: 7}),
      delivery: jest.fn().mockResolvedValue({groups: []}),
      recipients: jest.fn().mockResolvedValue({domains: ['partner.test'], addresses: [], can_approve: true}),
      approveRecipient: jest.fn().mockResolvedValue({}), unapproveRecipient: jest.fn().mockResolvedValue({}),
      get: jest.fn().mockResolvedValue({template: {parameters: []}}), createSchedule: jest.fn().mockResolvedValue({}),
    };
    render(<Sched client={client} templates={[{id: 't1', name: 'Estate'}]} />);
    const region = await screen.findByRole('region', {name: 'Approved recipients'});
    expect(region).toHaveTextContent('Domain partner.test');
    fireEvent.change(within(region).getByLabelText('Domain or address'), {target: {value: 'new.test'}});
    fireEvent.click(within(region).getByRole('button', {name: 'Approve'}));
    await waitFor(() => expect(client.approveRecipient).toHaveBeenCalledWith('domain', 'new.test'));
    fireEvent.click(within(region).getByRole('button', {name: 'Remove domain partner.test'}));
    await waitFor(() => expect(client.unapproveRecipient).toHaveBeenCalledWith('domain', 'partner.test'));
    expect(screen.getByRole('combobox', {name: 'What it makes'})).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Schedule name'), {target: {value: 'Weekly send'}});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Template'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Estate'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'What it makes'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: /Send after sign-off/}));
    fireEvent.change(await screen.findByLabelText('Send to'), {target: {value: 'ann@example.test'}});
    fireEvent.click(screen.getByRole('button', {name: 'Create schedule'}));
    await waitFor(() => expect(client.createSchedule).toHaveBeenCalledWith('Weekly send', 't1', expect.objectContaining({mode: 'send', delivery: {channel: 'email', formats: ['pdf'], to: ['ann@example.test']}})));
  });
});

describe('ReportEditor selection and the icon-bar commands', () => {
  beforeEach(() => { reportSelection.reset(); });
  const header = (n) => screen.getByLabelText(new RegExp(`^Part ${n},`)).firstElementChild;

  it('offers a command only for the part chosen, and runs it', async () => {
    const client = makeClient();
    await openEditor(client);
    expect(reportCommands.has('report.part.reset')).toBe(false);
    act(() => { fireEvent.click(header(3)); });
    expect(reportSelection.get().partKey).toBe('c');
    await waitFor(() => expect(reportCommands.has('report.part.reset')).toBe(true));
    expect(reportCommands.has('report.part.up')).toBe(false);
    act(() => { reportCommands.run('report.part.reset'); });
    await waitFor(() => expect(client.editPart).toHaveBeenCalledWith('r1', 4, 'revert', {key: 'c'}));
    act(() => { fireEvent.click(header(4)); });
    await waitFor(() => expect(reportCommands.has('report.part.up')).toBe(true));
    expect(reportCommands.has('report.part.reset')).toBe(false);
  });

  it('shows the key to the marks and the waiting field and gap in their own style', async () => {
    await openEditor(makeClient());
    expect(screen.getByRole('group', {name: 'Key to the marks'})).toHaveTextContent('Waiting for you to write');
    expect(screen.getByLabelText(/^Part 5,/).style.outline).toMatch(/dashed/);
    expect(screen.getByLabelText(/^Part 6,/).style.outline).toMatch(/dotted/);
  });
});
