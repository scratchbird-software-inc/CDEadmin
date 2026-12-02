/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Dialogs of the Analytics library (docs/ANALYTICS_MODULE.md AN-LIB-11, 12, 16, 18, 19): a collection, moving a job, tags (on the job
 * and across the library), and the typed confirmations of permanent deletion and of emptying the trash. Organising never changes a job's
 * revision, so none of these asks about a frozen job; what a level allows is decided by the server and shown by disabling here.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};

/** The collections as indented choices, parents before children; ``skip`` leaves out a collection and what is inside it. */
export function collectionChoices(collections, skip = null) {
  const out = [];
  const walk = (parentId, depth) => collections.filter((c) => (c.parent_id || null) === parentId && c.collection_id !== skip).forEach((c) => {
    out.push({value: c.collection_id, label: `${' '.repeat(depth)}${c.name}`, level: c.level});
    walk(c.collection_id, depth + 1);
  });
  walk(null, 0);
  return out;
}

export function CollectionDialog({open, collection, collections, onSave, onClose, busy = false, error = ''}) {
  const [name, setName] = useState('');
  const [parent, setParent] = useState('');
  useEffect(() => {
    if (!open) return;
    setName(collection?.name || '');
    setParent(collection?.parent_id || '');
  }, [open, collection]);
  const editing = Boolean(collection);
  const choices = [{value: '', label: gettext('(top level)')}, ...collectionChoices(collections, collection?.collection_id)
    .filter((c) => ['edit', 'manage'].includes(c.level))];
  return (
    <Dialog open={open} title={editing ? gettext('Collection') : gettext('New collection')} size="small" busy={busy} validationError={error} onClose={onClose}
      defaultAction={() => onSave({name: name.trim(), parent_id: parent || null})}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!name.trim()} onClick={() => onSave({name: name.trim(), parent_id: parent || null})}>
            {editing ? gettext('Save') : gettext('Create')}
          </Button>
        </>
      )}>
      <Stack gap="standard">
        <TextField autoFocus required label={gettext('Name')} value={name} onChange={(e) => setName(e.target.value)} />
        <Select label={gettext('Inside')} value={parent} onChange={setParent} options={choices}
          helperText={gettext('Collections nest up to 16 deep; a name is unique among its siblings.')} />
      </Stack>
    </Dialog>
  );
}
CollectionDialog.propTypes = {open: PropTypes.bool, collection: PropTypes.object, collections: PropTypes.array.isRequired, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string};

export function MoveDialog({open, job, collections, onSave, onClose, busy = false, error = ''}) {
  const [target, setTarget] = useState('');
  useEffect(() => { if (open) setTarget(job?.collection_id || ''); }, [open, job]);
  const choices = [{value: '', label: gettext('(no collection)')}, ...collectionChoices(collections).filter((c) => ['edit', 'manage'].includes(c.level))];
  return (
    <Dialog open={open} title={gettext('Move to a collection')} size="small" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={target === (job?.collection_id || '')} onClick={() => onSave(target || null)}>{gettext('Move')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Box>{job?.name}</Box>
        <Select label={gettext('Collection')} value={target} onChange={setTarget} options={choices}
          helperText={gettext('Filing a job never changes its revision, so an approved job can be moved. Only collections you may add to are listed.')} />
      </Stack>
    </Dialog>
  );
}
MoveDialog.propTypes = {open: PropTypes.bool, job: PropTypes.object, collections: PropTypes.array.isRequired, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string};

/** Tags of the selected job (add, remove) and of the whole library (rename, delete across the jobs you may edit). */
export function TagsDialog({open, job, tags, canEdit, onAdd, onRemove, onRename, onDelete, onClose, busy = false, error = ''}) {
  const [text, setText] = useState('');
  const [renaming, setRenaming] = useState({});
  useEffect(() => { if (open) { setText(''); setRenaming({}); } }, [open]);
  const mine = job?.tags || [];
  return (
    <Dialog open={open} title={gettext('Tags')} size="medium" busy={busy} validationError={error} onClose={onClose}
      actions={<Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>}>
      <Stack gap="standard">
        <Box sx={{fontWeight: 600}}>{job ? `${gettext('Tags of')} ${job.name}` : gettext('Tags')}</Box>
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          {mine.length === 0 && <span style={hint}>{gettext('No tags yet.')}</span>}
          {mine.map((t) => (
            <Box key={t} sx={{display: 'inline-flex', alignItems: 'center', gap: 0.5, padding: '2px 8px', borderRadius: 12, fontSize: '0.8125rem', background: 'var(--sr-selection, #dbeafe)'}}>
              <span>{t}</span>
              <button type="button" aria-label={`${gettext('Remove tag')} ${t}`} disabled={!canEdit || busy} onClick={() => onRemove(t)}
                style={{border: 'none', background: 'transparent', cursor: canEdit ? 'pointer' : 'default'}}>×</button>
            </Box>
          ))}
        </Box>
        {job && (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <TextField label={gettext('Add a tag')} value={text} disabled={!canEdit} onChange={(e) => setText(e.target.value)} />
            <Button disabled={!canEdit || busy || !text.trim()} onClick={() => { onAdd(text.trim()); setText(''); }}>{gettext('Add tag')}</Button>
          </Box>
        )}
        {job && !canEdit && <Banner status="info">{gettext('You need edit access to change the tags of this job.')}</Banner>}
        <Box sx={{fontWeight: 600, mt: 1}}>{gettext('All tags in the library')}</Box>
        {tags.length === 0 && <span style={hint}>{gettext('No tags yet.')}</span>}
        {tags.map((t) => (
          <Box key={t.tag} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <TextField label={`${gettext('Tag')} (${t.count})`} value={renaming[t.tag] ?? t.tag} onChange={(e) => setRenaming((cur) => ({...cur, [t.tag]: e.target.value}))} />
            <Button disabled={busy || !(renaming[t.tag] || '').trim() || renaming[t.tag] === t.tag} onClick={() => onRename(t.tag, renaming[t.tag].trim())}>{gettext('Rename')}</Button>
            <Button disabled={busy} onClick={() => onDelete(t.tag)}>{gettext('Delete')}</Button>
          </Box>
        ))}
        <span style={hint}>{gettext('Renaming or deleting a tag changes it on the jobs you may edit; jobs you can only view keep it.')}</span>
      </Stack>
    </Dialog>
  );
}
TagsDialog.propTypes = {open: PropTypes.bool, job: PropTypes.object, tags: PropTypes.array.isRequired, canEdit: PropTypes.bool, onAdd: PropTypes.func.isRequired,
  onRemove: PropTypes.func.isRequired, onRename: PropTypes.func.isRequired, onDelete: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool, error: PropTypes.string};

/** A deletion that cannot be undone: the person types the exact word (the job's name, or EMPTY) before the button works. */
export function TypedConfirmDialog({open, title, message, word, actionLabel, onConfirm, onClose, busy = false, error = ''}) {
  const [typed, setTyped] = useState('');
  useEffect(() => { if (open) setTyped(''); }, [open]);
  return (
    <Dialog open={open} title={title} size="small" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="danger" loading={busy} disabled={typed !== word} onClick={() => onConfirm(typed)}>{actionLabel}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Banner status="warning">{message}</Banner>
        <TextField autoFocus label={`${gettext('Type')} ${word} ${gettext('to confirm')}`} value={typed} onChange={(e) => setTyped(e.target.value)} />
      </Stack>
    </Dialog>
  );
}
TypedConfirmDialog.propTypes = {open: PropTypes.bool, title: PropTypes.string.isRequired, message: PropTypes.string.isRequired, word: PropTypes.string,
  actionLabel: PropTypes.string.isRequired, onConfirm: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string};
