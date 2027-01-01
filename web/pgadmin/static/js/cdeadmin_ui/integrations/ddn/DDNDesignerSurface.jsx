/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextArea} from '../../primitives/Field';
import {Banner} from '../../feedback/Indicators';
import FormReference from '../../navigation/FormReference';
import {
  ddnAssetPayload,
  validateDDNAssetRef,
  validateDDNFiles,
  validateDDNSnapshot,
} from './contracts';
import {DDNViewerSurface} from './DDNViewerSurface';
import {DesignStoreClient} from './sharedDesignLibrary';

const LABELS = Object.freeze({
  clean: 'Saved',
  dirty: 'Unsaved changes',
  saving: 'Saving',
  'saved-newer-edits': 'Saved; newer changes remain',
  'save-failed': 'Save failed',
  'external-conflict': 'External conflict',
});

// The first view a file declares, or nothing: the host then chooses.
const firstView = (text) => /^view\s+(?:"((?:[^"]|"")*)"|(\S+))/m.exec(text || '')?.slice(1).find(Boolean)?.replaceAll('""', '"');

/**
 * ScratchBird Studio Native SBN Designer Surface.
 * Replaces the proof-of-concept `@ddn/standalone` designer with ScratchBird Studio's
 * own host-tiled interactive canvas, node drag-to-pin, optional split SBN source
 * editor, and coherent `cdeadmin.ddn-asset.v1` persistence.
 */
export function DDNDesignerSurface(props) {
  const {
    files,
    snapshot,
    assetRef,
    readOnly = false,
    saveAsset,
    executeCommand,
    onExport,
    client: suppliedClient = null,
  } = props;

  const callbacks = useRef(props);
  callbacks.current = props;

  const initialSeed = useMemo(() => {
    if (snapshot) {
      const validated = validateDDNSnapshot(snapshot);
      return {
        files: {...validated.files},
        entry: validated.entry,
        view: validated.view,
      };
    }
    const validatedFiles = validateDDNFiles(files || {'model.sbnd': 'version sbnd_v1.00\n'});
    const entryName = Object.keys(validatedFiles)[0];
    return {
      files: {...validatedFiles},
      entry: entryName,
      view: firstView(validatedFiles[entryName]) || 'main',
    };
  }, [files, snapshot]);

  const [draftFiles, setDraftFiles] = useState(initialSeed.files);
  const [activeEntry, setActiveEntry] = useState(initialSeed.entry);
  const [activeView, setActiveView] = useState(initialSeed.view);
  const [persistence, setPersistence] = useState('clean');
  const [error, setError] = useState(null);
  const [ready, setReady] = useState(false);
  const [showSource, setShowSource] = useState(false);
  const [selectedNodeId, setSelectedNodeId] = useState('');

  const assetRefState = useRef(
    assetRef ? validateDDNAssetRef(assetRef) : null
  );
  const latestRef = useRef({
    files: initialSeed.files,
    entry: initialSeed.entry,
    view: initialSeed.view,
    persistence: 'clean',
    revision: 1,
  });

  useEffect(() => {
    assetRefState.current = assetRef ? validateDDNAssetRef(assetRef) : null;
  }, [assetRef]);

  useEffect(() => {
    setDraftFiles(initialSeed.files);
    setActiveEntry(initialSeed.entry);
    setActiveView(initialSeed.view);
    setPersistence('clean');
    setError(null);
    latestRef.current = {
      files: initialSeed.files,
      entry: initialSeed.entry,
      view: initialSeed.view,
      persistence: 'clean',
      revision: 1,
    };
  }, [initialSeed]);

  const host = useMemo(() => suppliedClient || new DesignStoreClient(), [suppliedClient]);

  const controller = useMemo(() => {
    const subscribers = new Set();
    const buildSnap = () =>
      validateDDNSnapshot({
        format: 'ddn-source-workspace@1',
        entry: latestRef.current.entry,
        view: latestRef.current.view,
        files: {...latestRef.current.files},
      });
    const buildState = () =>
      Object.freeze({
        entry: latestRef.current.entry,
        view: latestRef.current.view,
        revision: latestRef.current.revision,
        readOnly: Boolean(readOnly),
        persistence: latestRef.current.persistence,
      });
    const notify = (evt) => {
      const st = buildState();
      for (const fn of subscribers) fn(st, evt);
      callbacks.current.onStateChange?.(st);
    };

    return {
      subscribe(fn) {
        if (typeof fn !== 'function') {
          throw new TypeError('Designer listener must be a function.');
        }
        subscribers.add(fn);
        return () => subscribers.delete(fn);
      },
      state: buildState,
      getFiles: () => ({...latestRef.current.files}),
      getSnapshot: buildSnap,
      // Only a finished save leaves nothing to lose: not one under way, failed, in conflict or overtaken by newer edits.
      isDirty: () => latestRef.current.persistence !== 'clean',
      async snapshot() {
        return buildSnap();
      },
      async beforeClose() {
        return latestRef.current.persistence !== 'clean';
      },
      async exportSVG() {
        const {files: drawn, entry, view} = latestRef.current;
        const svg = (await host.compileDdnScene({files: drawn, entry, view, includeSvg: true}))?.svg;
        if (!svg) throw new Error(gettext('The server could not draw this diagram.'));
        return svg;
      },
      async save(authorityFn) {
        const fn = authorityFn || callbacks.current.saveAsset;
        if (typeof fn !== 'function') {
          throw new TypeError('Asset save authority must be a function.');
        }
        const currentAsset = assetRefState.current;
        if (!currentAsset) {
          throw new Error('Designer session is not bound to an AssetRef.');
        }
        latestRef.current.persistence = 'saving';
        setPersistence('saving');
        setError(null);
        notify({type: 'saving'});
        try {
          const captured = buildSnap();
          const rev = latestRef.current.revision;
          const res = await fn(ddnAssetPayload(currentAsset, captured), {
            expectedAssetVersion: currentAsset.assetVersion,
            sourceRevision: rev,
          });
          if (res?.assetRef) {
            assetRefState.current = validateDDNAssetRef(res.assetRef);
          }
          const newerEdits = latestRef.current.revision !== rev;
          const nextState = newerEdits ? 'saved-newer-edits' : 'clean';
          latestRef.current.persistence = nextState;
          setPersistence(nextState);
          notify({type: 'saved', revision: rev, result: res});
          return res;
        } catch (saveErr) {
          const failState =
            saveErr?.code === 'asset_conflict'
              ? 'external-conflict'
              : 'save-failed';
          latestRef.current.persistence = failState;
          setPersistence(failState);
          setError(saveErr);
          notify({type: 'save-error', error: saveErr});
          throw saveErr;
        }
      },
      destroy() {
        subscribers.clear();
      },
      _notifySessionEdit(nextFiles, nextEntry, nextView) {
        latestRef.current.files = nextFiles;
        latestRef.current.entry = nextEntry;
        latestRef.current.view = nextView;
        latestRef.current.revision += 1;
        latestRef.current.persistence = 'dirty';
        setPersistence('dirty');
        const snap = buildSnap();
        notify({type: 'session'});
        callbacks.current.onChange?.(snap, {type: 'session'});
      },
    };
  }, [host, readOnly]);

  useEffect(() => {
    if (readOnly) return undefined;
    setReady(true);
    callbacks.current.onReady?.(controller);
    return () => controller.destroy();
  }, [controller, readOnly]);

  const handlePinNode = useCallback(
    async (nodeId, _x, _y, move) => {
      if (readOnly || !move) return;
      const revision = latestRef.current.revision;
      try {
        const moved = await host.compileDdnScene({
          files: latestRef.current.files, entry: activeEntry, view: activeView, place: {target: nodeId, dx: move.dx, dy: move.dy},
        });
        if (!moved?.files || latestRef.current.revision !== revision) return;      // the source was edited meanwhile: that edit stands
        setDraftFiles(moved.files);
        controller._notifySessionEdit(moved.files, activeEntry, activeView);
        setError(null);
      } catch (failure) {
        setError(failure);
      }
    },
    [activeEntry, activeView, controller, host, readOnly]
  );

  const handleSourceEdit = (evt) => {
    const nextText = evt?.target ? evt.target.value : String(evt ?? '');
    const nextFiles = {...latestRef.current.files, [activeEntry]: nextText};
    setDraftFiles(nextFiles);
    controller._notifySessionEdit(nextFiles, activeEntry, activeView);
  };

  if (readOnly) {
    return (
      <DDNViewerSurface
        files={files}
        snapshot={snapshot}
        client={host}
        onExport={onExport}
        onError={props.onError}
        executeCommand={executeCommand}
      />
    );
  }

  const run = async (id, invoke) => {
    try {
      await (executeCommand
        ? executeCommand(id, {invoke, enabled: ready})
        : invoke());
    } catch (failure) {
      setError(failure);
      callbacks.current.onError?.(failure);
    }
  };

  return (
    <Box
      data-cde-surface="diagram.ddn.designer"
      sx={{
        height: '100%',
        minHeight: 0,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <Box
        component="header"
        sx={{display: 'flex', gap: 1, p: 0.5, alignItems: 'center'}}
      >
        <FormReference formKey="ddn-designer" />
        <Button
          disabled={!ready || !saveAsset || !assetRef || persistence === 'saving'}
          onClick={() =>
            run('ddn.designer.save', () => controller.save(saveAsset))
          }
        >
          Save
        </Button>
        <Button
          disabled={!ready}
          onClick={() =>
            run('ddn.designer.export', async () => {
              const captured = await controller.snapshot();
              const svg = await controller.exportSVG();
              onExport?.(svg, captured);
            })
          }
        >
          Export SVG
        </Button>
        <Button onClick={() => setShowSource((cur) => !cur)}>
          {showSource ? 'Hide SBN Source' : 'SBN Source'}
        </Button>
        <Box role="status" sx={{ml: 'auto', fontSize: '0.8rem'}}>
          {ready ? LABELS[persistence] || 'Saved' : 'Opening Designer'}
        </Box>
      </Box>

      {error && <Banner status="error">{error.message}</Banner>}

      <Box
        aria-label="SBN Designer"
        sx={{
          flex: 1,
          minHeight: 400,
          display: 'grid',
          gridTemplateColumns: showSource ? '1fr 380px' : '1fr',
          overflow: 'hidden',
        }}
      >
        <DDNViewerSurface
          files={draftFiles}
          entry={activeEntry}
          view={activeView}
          editable
          selectedNodeId={selectedNodeId}
          onSelectNode={(n) => setSelectedNodeId(n?.id || '')}
          onPinNode={handlePinNode}
          onSelectionChange={(sel) => {
            if (sel?.entry) setActiveEntry(sel.entry);
            if (sel?.view) {
              setActiveView(sel.view);
              latestRef.current.view = sel.view;
            }
          }}
          client={host}
          onExport={(svg) => {
            controller.snapshot().then((cap) => onExport?.(svg, cap));
          }}
          onError={props.onError}
        />

        {showSource && (
          <Box
            sx={{
              borderLeft: '1px solid',
              borderColor: 'divider',
              p: 1,
              display: 'flex',
              flexDirection: 'column',
              minHeight: 0,
            }}
          >
            <TextArea
              label={`SBN Source (${activeEntry})`}
              rows={22}
              value={draftFiles[activeEntry] || ''}
              onChange={handleSourceEdit}
            />
          </Box>
        )}
      </Box>
    </Box>
  );
}

DDNDesignerSurface.propTypes = {
  files: PropTypes.object,
  snapshot: PropTypes.object,
  assetRef: PropTypes.object,
  client: PropTypes.object,
  readOnly: PropTypes.bool,
  saveAsset: PropTypes.func,
  executeCommand: PropTypes.func,
  onChange: PropTypes.func,
  onExport: PropTypes.func,
  onReady: PropTypes.func,
  onError: PropTypes.func,
  onStateChange: PropTypes.func,
};
