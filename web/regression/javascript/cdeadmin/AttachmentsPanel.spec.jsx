/*
 * The shared Attachments panel (docs/ATTACHMENTS.md): thumbnails and a list, attach a file or a link, remove with a second click, mark sensitive, and the host's refusal shown.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import AttachmentsPanel from 'sources/cdeadmin_ui/attachments/AttachmentsPanel';

const Panel = withTheme(AttachmentsPanel);
const listing = (over = {}) => ({
  items: [
    {id: 'a1', kind: 'image', title: 'Rack front', note: '', file_name: 'rack.png', media_type: 'image/png', size: 2048, sensitive: false},
    {id: 'a2', kind: 'document', title: 'Manual', note: 'v2', file_name: 'm.pdf', media_type: 'application/pdf', size: 3145728, sensitive: false},
    {id: 'a3', kind: 'link', title: 'Drivers', note: '', url: 'https://vendor.example/d', link_state: 'not_checked', sensitive: true}],
  can_attach: true, can_remove: true, can_see_sensitive: true, limit: 52428800, ...over});
const fake = (over) => ({
  list: jest.fn().mockResolvedValue(listing(over)), addFile: jest.fn().mockResolvedValue({}), addLink: jest.fn().mockResolvedValue({}), remove: jest.fn().mockResolvedValue({}),
  setSensitive: jest.fn().mockResolvedValue({}), fileUrl: (id) => `/f/${id}`});

describe('AttachmentsPanel', () => {
  it('shows photos as thumbnails, documents with their size and links as links that are not checked', async () => {
    render(<Panel ownerKind="hr.host" ownerId="host:gw" client={fake()} />);
    expect(await screen.findByAltText('Rack front')).toHaveAttribute('src', '/f/a1');
    expect(screen.getByText('Manual')).toHaveAttribute('download');
    expect(screen.getByText(/m.pdf, 3.0 MiB/)).toBeInTheDocument();
    expect(screen.getByText('Drivers')).toHaveAttribute('href', 'https://vendor.example/d');
    expect(screen.getByText('Drivers')).toHaveAttribute('rel', expect.stringContaining('noopener'));
    expect(screen.getByText(/not checked/)).toBeInTheDocument();
  });
  it('removes only after a second click, and marks sensitive', async () => {
    const c = fake();
    render(<Panel ownerKind="hr.host" ownerId="host:gw" client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Remove Manual'}));
    expect(c.remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', {name: 'Confirm remove Manual'}));
    await waitFor(() => expect(c.remove).toHaveBeenCalledWith('a2'));
    fireEvent.click(await screen.findByRole('button', {name: 'Mark sensitive Rack front'}));
    await waitFor(() => expect(c.setSensitive).toHaveBeenCalledWith('a1', true));
  });
  it('attaches a link and shows the host refusal in the page', async () => {
    const c = fake();
    c.addLink.mockRejectedValueOnce({response: {data: {errormsg: 'Only http and https addresses are accepted.'}}});
    render(<Panel ownerKind="hr.host" ownerId="host:gw" client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Attach a link'}));
    fireEvent.change(screen.getByLabelText(/Address/), {target: {value: 'ftp://x'}});
    fireEvent.change(screen.getByLabelText('Title'), {target: {value: 'Site'}});
    fireEvent.click(screen.getByRole('button', {name: 'Attach'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Only http and https');
    fireEvent.change(screen.getByLabelText(/Address/), {target: {value: 'https://x.example'}});
    fireEvent.click(screen.getByRole('button', {name: 'Attach'}));
    await waitFor(() => expect(c.addLink).toHaveBeenLastCalledWith('hr.host', 'host:gw', 'https://x.example', 'Site', '', false));
  });
  it('offers no attach or remove without the permission, and says so', async () => {
    render(<Panel ownerKind="hr.host" ownerId="host:gw" client={fake({can_attach: false, can_remove: false})} />);
    expect(await screen.findByText(/needs the permission to attach/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: /Remove/})).toBeNull();
  });
  it('attaches a chosen file', async () => {
    const c = fake();
    render(<Panel ownerKind="hr.host" ownerId="host:gw" client={c} open="file" />);
    const input = await screen.findByLabelText('File');
    const file = new File(['x'], 'rack.png', {type: 'image/png'});
    fireEvent.change(input, {target: {files: [file]}});
    fireEvent.click(screen.getByRole('button', {name: 'Attach'}));
    await waitFor(() => expect(c.addFile).toHaveBeenCalledWith('hr.host', 'host:gw', file, {title: '', note: '', sensitive: false}));
  });
});
