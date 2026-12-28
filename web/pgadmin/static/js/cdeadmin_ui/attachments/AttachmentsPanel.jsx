/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The Attachments tab and card, the same in every module (docs/ATTACHMENTS.md AT-01 to AT-05, AT-07, AT-10): photos as thumbnails, documents and links in a list,
// attach by choosing a file or pasting an address, remove, and mark sensitive. Nothing is fetched or opened by itself: a link is a link the person follows, a file is a
// download, and only an image of a safe type is shown inline. The host decides what the person may do and the panel shows what the host says.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../primitives/Button';
import {Checkbox} from '../primitives/Choice';
import {Box} from '../primitives/Layout';
import {TextField} from '../primitives/Field';
import {AttachmentsClient} from './attachmentsClient';

const size = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MiB` : n >= 1024 ? `${Math.round(n / 1024)} KiB` : `${n} B`);
const reason = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

export default function AttachmentsPanel({ownerKind, ownerId, client: given, open}) {
  const [client] = useState(() => given || new AttachmentsClient());
  const [data, setData] = useState(null);
  const [message, setMessage] = useState(null);
  const [form, setForm] = useState(open || null);
  const [title, setTitle] = useState('');
  const [note, setNote] = useState('');
  const [url, setUrl] = useState('');
  const [sensitive, setSensitive] = useState(false);
  const [file, setFile] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => { if (open) setForm(open); }, [open]);
  useEffect(() => {
    let live = true;
    client.list(ownerKind, ownerId).then((a) => { if (live) setData(a); }).catch((e) => { if (live) setMessage(reason(e)); });
    return () => { live = false; };
  }, [client, ownerKind, ownerId, tick]);
  const run = async (work) => { setMessage(null); try { await work(); reload(); } catch (e) { setMessage(reason(e)); } };
  const done = () => { setForm(null); setTitle(''); setNote(''); setUrl(''); setSensitive(false); setFile(null); };
  if (!data) return <Box sx={{padding: 1}}>{message ? <div role="alert">{message}</div> : gettext('Reading attachments…')}</Box>;
  const images = data.items.filter((i) => i.kind === 'image');
  const others = data.items.filter((i) => i.kind !== 'image');
  return (
    <Box component="section" aria-label={gettext('Attachments')} data-testid="attachments" sx={{paddingTop: 1}}>
      <h4 style={{margin: '0 0 4px'}}>{gettext('Attachments')}</h4>
      {message ? <div role="alert">{message}</div> : null}
      {data.items.length === 0 ? <div>{gettext('Nothing is attached.')}</div> : null}
      {images.length ? (
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          {images.map((i) => (
            <figure key={i.id} style={{margin: 0, maxWidth: 160}}>
              <a href={client.fileUrl(i.id)} target="_blank" rel="noopener noreferrer"><img src={client.fileUrl(i.id)} alt={i.title} style={{maxWidth: 160, maxHeight: 120}} /></a>
              <figcaption>{i.title}{i.sensitive ? ` (${gettext('sensitive')})` : ''}</figcaption>
              {data.can_remove ? (confirm === i.id
                ? <Button intent="danger" aria-label={`${gettext('Confirm remove')} ${i.title}`} onClick={() => run(async () => { await client.remove(i.id); setConfirm(null); })}>{gettext('Confirm remove')}</Button>
                : <Button aria-label={`${gettext('Remove')} ${i.title}`} onClick={() => setConfirm(i.id)}>{gettext('Remove')}</Button>) : null}
              {data.can_attach ? <Button aria-label={`${i.sensitive ? gettext('Not sensitive') : gettext('Mark sensitive')} ${i.title}`} onClick={() => run(() => client.setSensitive(i.id, !i.sensitive))}>{i.sensitive ? gettext('Not sensitive') : gettext('Mark sensitive')}</Button> : null}
            </figure>))}
        </Box>) : null}
      {others.length ? (
        <table aria-label={gettext('Documents and links')} style={{borderCollapse: 'collapse'}}><tbody>
          {others.map((i) => (
            <tr key={i.id}>
              <td>{i.kind === 'link'
                ? <a href={i.url} target="_blank" rel="noopener noreferrer">{i.title}</a>
                : <a href={client.fileUrl(i.id)} download>{i.title}</a>}{i.sensitive ? ` (${gettext('sensitive')})` : ''}</td>
              <td>{i.kind === 'link' ? `${i.url} (${gettext('not checked')})` : `${i.file_name}, ${size(i.size || 0)}`}</td><td>{i.note}</td>
              <td>{data.can_remove ? (confirm === i.id
                ? <Button intent="danger" aria-label={`${gettext('Confirm remove')} ${i.title}`} onClick={() => run(async () => { await client.remove(i.id); setConfirm(null); })}>{gettext('Confirm remove')}</Button>
                : <Button aria-label={`${gettext('Remove')} ${i.title}`} onClick={() => setConfirm(i.id)}>{gettext('Remove')}</Button>) : null}</td></tr>))}
        </tbody></table>) : null}
      {data.can_attach ? (
        <Box sx={{display: 'flex', gap: 1, paddingTop: 1}}>
          <Button aria-pressed={form === 'file'} onClick={() => setForm(form === 'file' ? null : 'file')}>{gettext('Attach a file')}</Button>
          <Button aria-pressed={form === 'link'} onClick={() => setForm(form === 'link' ? null : 'link')}>{gettext('Attach a link')}</Button>
        </Box>) : <div>{gettext('Attaching needs the permission to attach.')}</div>}
      {data.can_attach && form ? (
        <Box component="form" aria-label={form === 'file' ? gettext('Attach a file') : gettext('Attach a link')} onSubmit={(e) => e.preventDefault()} sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap', paddingTop: 1}}>
          {form === 'file'
            ? <label>{gettext('File')} ({gettext('up to')} {size(data.limit)}) <input type="file" aria-label={gettext('File')} onChange={(e) => setFile(e.target.files && e.target.files[0])} /></label>
            : <TextField label={gettext('Address (http or https)')} value={url} onChange={(e) => setUrl(e.target.value)} />}
          <TextField label={gettext('Title')} value={title} onChange={(e) => setTitle(e.target.value)} />
          <TextField label={gettext('Note')} value={note} onChange={(e) => setNote(e.target.value)} />
          <Checkbox label={gettext('Sensitive')} checked={sensitive} onChange={(checked) => setSensitive(Boolean(checked))} />
          <Button intent="primary" disabled={form === 'file' ? !file : !url.trim() || !title.trim()}
            onClick={() => run(async () => { if (form === 'file') await client.addFile(ownerKind, ownerId, file, {title, note, sensitive}); else await client.addLink(ownerKind, ownerId, url.trim(), title.trim(), note, sensitive); done(); })}>{gettext('Attach')}</Button>
        </Box>) : null}
    </Box>
  );
}
AttachmentsPanel.propTypes = {ownerKind: PropTypes.string.isRequired, ownerId: PropTypes.string.isRequired, client: PropTypes.object, open: PropTypes.string};
