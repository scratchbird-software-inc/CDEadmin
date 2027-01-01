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
import {Select} from '../../primitives/Choice';
import {EmptyState} from '../../feedback/EmptyState';
import {ProgressOverlay} from '../../feedback/ProgressOverlay';
import {StatusBadge} from '../../status/StatusBadge';
import FormReference from '../../navigation/FormReference';
import {validateDDNFiles, validateDDNSnapshot} from './contracts';
import {upgradeFileName} from './format';
import {DesignStoreClient} from './sharedDesignLibrary';
import {StudioTiledCanvas} from './StudioTiledCanvas';

function discoverFileEntries(sourceFiles, primaryEntry, compiledScene) {
  const names = Object.keys(sourceFiles || {});
  if (!names.length) {
    const fallbackViews = compiledScene?.views?.length
      ? compiledScene.views
      : [{id: 'main', name: 'main'}];
    return [{file: primaryEntry || 'model.sbnd', views: fallbackViews}];
  }
  return names.map((fileName) => {
    const views = fileName === primaryEntry ? compiledScene?.views : compiledScene?.file_views?.[fileName];
    return {file: fileName, views: (views || []).map((v) => ({id: v.id, name: v.name || v.id}))};
  });
}

// A picture in a narrow panel is scrolled rather than made too small to read.
const SMALLEST_SCALE = 0.6;

// What a tile takes in the browser: its text, and the page elements made from it.
const tileSize = (tile) => 8 * (tile.widgets || []).reduce((sum, w) => sum + (w.markup?.length || 4000), 0) +
  6000 * ((tile.nodes || []).length + (tile.edges || []).length);

// Add new tiles and, over the person's memory setting, let go of the ones that are not in view, those longest here first.
export function keepTiles(held, added, shown, megabytes) {
  const tiles = {...held, ...added};
  let size = Object.values(tiles).reduce((sum, tile) => sum + tileSize(tile), 0);
  const inView = new Set(shown || []);
  for (const coord of Object.keys(tiles)) {
    if (size <= megabytes * 1048576) break;
    if (inView.has(coord)) continue;
    size -= tileSize(tiles[coord]);
    delete tiles[coord];
  }
  return tiles;
}

function chooseEntryAndView(entries, requestedEntry, requestedView) {
  const firstFile = entries[0] || {
    file: 'model.sbnd',
    views: [{id: 'main', name: 'main'}],
  };
  const fileObj =
    entries.find((f) => f.file === requestedEntry) || firstFile;
  const viewObj =
    fileObj.views.find((v) => v.id === requestedView) ||
    fileObj.views[0] || {id: 'main', name: 'main'};
  return {entry: fileObj.file, view: viewObj.id};
}

/**
 * ScratchBird Studio Native Shared Diagram, Dashboard, Cube & Wireframe Viewer.
 * Delegates layout, orthogonal routing and spatial `(tx, ty)` tiling to the
 * ScratchBird Studio Python host (`studio_scene_engine.py`) with zero `@ddn/standalone`
 * runtime usage.
 */
export function DDNViewerSurface(props) {
  const {
    files,
    snapshot,
    entry,
    view,
    projectId = '',
    designId = '',
    version = null,
    initialScene = null,
    client: suppliedClient = null,
    presentation = false,
    viewSelection = false,
    showViewSelector = true,
    liveData,
    selectedNodeId = '',
    onSelectNode,
    onSelectMark,
    selectedMark = '',
    editable = false,
    onPinNode,
    canvasMinHeight,
    // A card inside a dashboard has its own export links; the Fit / zoom /
    // diagnostics bar of a full viewer would only take its room.
    compact = false,
  } = props;

  const callbacks = useRef(props);
  callbacks.current = props;

  const canvasApiRef = useRef(null);
  const retained = useRef(null);
  const prevRequested = useRef({entry: '', view: ''});

  const activeClient = useMemo(() => suppliedClient || new DesignStoreClient(), [suppliedClient]);

  const sourceFiles = useMemo(() => {
    try {
      if (snapshot) return validateDDNSnapshot(snapshot).files;
      if (files) return validateDDNFiles(files);
      return null;
    } catch (err) {
      return {__validationError: err};
    }
  }, [files, snapshot]);

  const sourceSignature = useMemo(() => {
    if (sourceFiles?.__validationError) return 'invalid';
    if (!sourceFiles) return `${projectId}:${designId}:${version ?? 'head'}`;
    const keys = Object.keys(sourceFiles);
    // Avoid stringifying megabytes repeatedly when sha/version is already known
    if (initialScene?.ddn_sha256 && projectId && designId) {
      return `${projectId}:${designId}:${version ?? 'head'}:${initialScene.ddn_sha256}`;
    }
    return JSON.stringify(
      keys.map((k) => [k, (sourceFiles[k] || '').length, sourceFiles[k]])
    );
  }, [sourceFiles, projectId, designId, version, initialScene?.ddn_sha256]);

  const requestedEntry = upgradeFileName(entry || snapshot?.entry || '');
  const requestedView = view || snapshot?.view || '';

  const [entries, setEntries] = useState([]);
  const [selection, setSelection] = useState({entry: '', view: ''});
  const [scene, setScene] = useState(null);
  const [loadedTiles, setLoadedTiles] = useState({});
  const [svgDataUri, setSvgDataUri] = useState('');
  const [pictureWidth, setPictureWidth] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // The whole diagram as one picture, drawn by the host
  const hostSvg = useCallback(async (drawn, chosen) => {
    const ways = [
      projectId && designId && activeClient.fetchDesignSvg &&
        (() => activeClient.fetchDesignSvg(projectId, designId, {version, view: chosen?.view || drawn?.view_id})),
      drawn?.scene && activeClient.compileDdnScene && (() => activeClient.compileDdnScene({scene: drawn.scene, includeSvg: true})),
      sourceFiles && !sourceFiles.__validationError && activeClient.compileDdnScene &&
        (() => activeClient.compileDdnScene({files: sourceFiles, entry: chosen?.entry, view: chosen?.view || drawn?.view_id, includeSvg: true})),
    ].filter(Boolean);
    let failure = null;
    for (const way of ways) {
      try {
        const svg = (await way())?.svg;
        if (svg) return svg;
      } catch (error) {
        failure = error;
      }
    }
    throw failure || new Error(gettext('The server could not draw this diagram.'));
  }, [activeClient, designId, projectId, sourceFiles, version]);

  const compileAndLoad = useCallback(
    async (targetEntry, targetView, allowInitialScene = false) => {
      if (sourceFiles?.__validationError) {
        throw sourceFiles.__validationError;
      }

      const fileNames = sourceFiles ? Object.keys(sourceFiles) : [];
      const activeEntry =
        (targetEntry && fileNames.includes(targetEntry) && targetEntry) ||
        fileNames[0] ||
        targetEntry ||
        'model.sbnd';

      // Fast Path 1: Pre-compiled host scene arrived with openSession()
      if (
        allowInitialScene &&
        initialScene &&
        (!targetView || initialScene.view_id === targetView)
      ) {
        const discovered = discoverFileEntries(
          sourceFiles,
          activeEntry,
          initialScene
        );
        const chosen = chooseEntryAndView(
          discovered,
          activeEntry,
          initialScene.view_id
        );
        const svgText = presentation ? await hostSvg(initialScene, chosen) : '';
        return {
          scene: initialScene,
          tiles: initialScene.loaded_tiles || {},
          entries: discovered,
          chosen,
          svgText,
        };
      }

      let hostFailure = null;

      // Fast Path 2: Saved design on host — stream view manifest + initial viewport tiles
      if (
        projectId &&
        designId &&
        typeof activeClient?.fetchDesignTiles === 'function'
      ) {
        try {
          const hostScene = await activeClient.fetchDesignTiles(
            projectId,
            designId,
            {
              version,
              view: targetView || undefined,
              tileSize: 1024,
            }
          );
          if (hostScene && hostScene.canvas_bounds) {
            const discovered = discoverFileEntries(
              sourceFiles,
              activeEntry,
              hostScene
            );
            const chosen = chooseEntryAndView(
              discovered,
              activeEntry,
              hostScene.view_id
            );
            const svgText = presentation ? await hostSvg(hostScene, chosen) : '';
            return {
              scene: hostScene,
              tiles: hostScene.loaded_tiles || {},
              entries: discovered,
              chosen,
              svgText,
            };
          }
        } catch (failure) {
          hostFailure = failure;                                  // remembered: if nothing else draws it, the person is told, not shown a different picture
        }
      }

      // Fast Path 3: Standalone/unsaved SBN workspace compiled on host
      if (
        sourceFiles &&
        typeof activeClient?.compileDdnScene === 'function'
      ) {
        try {
          const hostScene = await activeClient.compileDdnScene({
            files: sourceFiles,
            entry: activeEntry,
            view: targetView || undefined,
            tileSize: 1024,
            includeSvg: Boolean(presentation),
          });
          if (hostScene && hostScene.canvas_bounds) {
            const discovered = discoverFileEntries(
              sourceFiles,
              activeEntry,
              hostScene
            );
            const chosen = chooseEntryAndView(
              discovered,
              activeEntry,
              hostScene.view_id
            );
            const svgText = presentation ? hostScene.svg || '' : '';
            return {
              scene: hostScene,
              tiles: hostScene.loaded_tiles || {},
              entries: discovered,
              chosen,
              svgText,
            };
          }
        } catch (failure) {
          hostFailure = failure;
        }
      }

      // There is no drawing without the host: a picture made here by other rules would differ from it and look like the diagram
      throw new Error(`${gettext('The server could not draw this diagram.')} ${hostFailure?.response?.data?.errormsg || hostFailure?.message || ''}`.trim());
    },
    [
      activeClient,
      designId,
      hostSvg,
      initialScene,
      presentation,
      projectId,
      sourceFiles,
      version,
    ]
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const propChanged =
      prevRequested.current.entry !== requestedEntry ||
      prevRequested.current.view !== requestedView;
    prevRequested.current = {entry: requestedEntry, view: requestedView};
    if (propChanged && (requestedEntry || requestedView)) {
      retained.current = null;
    }

    const desiredEntry =
      viewSelection && retained.current?.entry
        ? retained.current.entry
        : requestedEntry;
    const desiredView =
      viewSelection && retained.current?.view
        ? retained.current.view
        : requestedView;

    compileAndLoad(desiredEntry, desiredView, true)
      .then((res) => {
        if (!active) return;
        retained.current = res.chosen;
        setEntries(res.entries);
        setSelection(res.chosen);
        setScene(res.scene);
        setLoadedTiles(res.tiles);
        if (presentation && res.svgText) {
          setSvgDataUri(
            `data:image/svg+xml;charset=utf-8,${encodeURIComponent(res.svgText)}`
          );
        } else {
          setSvgDataUri('');
        }
        setLoading(false);
        callbacks.current.onSelectionChange?.(res.chosen);
        callbacks.current.onReady?.({
          entry: res.chosen.entry,
          view: res.chosen.view,
          svg: res.svgText || '',
          diagnostics: res.scene.diagnostics || [],
          scene: res.scene,
        });
      })
      .catch((failure) => {
        if (!active) return;
        setScene(null);
        setLoadedTiles({});
        setSvgDataUri('');
        setError(failure);
        setLoading(false);
        callbacks.current.onError?.(failure);
      });

    return () => {
      active = false;
    };
  }, [
    compileAndLoad,
    liveData,
    presentation,
    requestedEntry,
    requestedView,
    sourceSignature,
    viewSelection,
  ]);

  const handleRequestTiles = useCallback(
    async (missingCoords, shown) => {
      if (!missingCoords?.length || !scene) return true;
      const view = selection.view || scene.view_id;
      const ask = async () => {
        if (projectId && designId && typeof activeClient?.fetchDesignTiles === 'function') {
          return activeClient.fetchDesignTiles(projectId, designId, {version, view, tileSize: scene.tile_size || 1024, coords: missingCoords});
        }
        if (scene.scene) {
          try {
            return await activeClient.compileDdnScene({scene: scene.scene, coords: missingCoords});
          } catch (failure) {
            if ((failure?.status ?? failure?.response?.status) !== 410) throw failure;     // 410: the host has let go of the scene, so it gets the files again
          }
        }
        if (!sourceFiles || sourceFiles.__validationError) return null;
        const again = await activeClient.compileDdnScene({
          files: sourceFiles, entry: selection.entry, view, tileSize: scene.tile_size || 1024, coords: missingCoords,
        });
        if (again?.scene) scene.scene = again.scene;
        return again;
      };
      try {
        const batch = await ask();
        if (!batch?.loaded_tiles) return false;
        setLoadedTiles((prev) => keepTiles(prev, batch.loaded_tiles, shown, scene.browser_memory || 256));
        return true;
      } catch {
        return false;                                  // what is loaded stays; the canvas asks again when the view moves
      }
    },
    [activeClient, designId, projectId, scene, selection.entry, selection.view, sourceFiles, version]
  );

  const chooseView = async (value) => {
    const [nextEntry, nextView] = String(value || '').split('\0');
    setLoading(true);
    setError(null);
    try {
      const res = await compileAndLoad(nextEntry, nextView, false);
      retained.current = res.chosen;
      setEntries(res.entries);
      setSelection(res.chosen);
      setScene(res.scene);
      setLoadedTiles(res.tiles);
      if (presentation && res.svgText) {
        setSvgDataUri(
          `data:image/svg+xml;charset=utf-8,${encodeURIComponent(res.svgText)}`
        );
      }
      setLoading(false);
      callbacks.current.onSelectionChange?.(res.chosen);
      callbacks.current.onReady?.({
        entry: res.chosen.entry,
        view: res.chosen.view,
        svg: res.svgText || '',
        diagnostics: res.scene.diagnostics || [],
        scene: res.scene,
      });
    } catch (failure) {
      setError(failure);
      setLoading(false);
      callbacks.current.onError?.(failure);
    }
  };

  const run = async (id, invoke) => {
    try {
      await (callbacks.current.executeCommand
        ? callbacks.current.executeCommand(id, {invoke, enabled: Boolean(scene)})
        : invoke());
    } catch (failure) {
      setError(failure);
      callbacks.current.onError?.(failure);
    }
  };

  const handleExportSvg = async () => {
    callbacks.current.onExport?.(await hostSvg(scene, selection), selection);
  };

  const options = entries.flatMap((file) =>
    file.views.map((item) => ({
      value: `${file.file}\0${item.id}`,
      label: `${file.file} / ${item.name || item.id}`,
    }))
  );

  const diagnosticsCount = scene?.diagnostics?.length || 0;

  return (
    <Box
      data-cde-surface="diagram.ddn.viewer"
      sx={{
        display: 'flex',
        flexDirection: 'column',
        height: presentation ? 'auto' : '100%',
        minHeight: 0,
      }}
    >
      <FormReference formKey="ddn-viewer" />
      {((presentation && viewSelection && options.length > 1) ||
        (!presentation && !compact)) && (
        <Box
          component="header"
          sx={{display: 'flex', gap: 1, alignItems: 'center', p: 0.5}}
        >
          {(presentation || showViewSelector) && (
            <Select
              label={presentation ? 'Dashboard view' : 'SBN view'}
              size="small"
              value={
                selection.entry ? `${selection.entry}\0${selection.view}` : ''
              }
              options={options}
              onChange={chooseView}
            />
          )}
          {!presentation && (
            <>
              <Button
                disabled={!scene}
                onClick={() =>
                  run('ddn.viewer.fit', () =>
                    canvasApiRef.current?.fitWorkarea?.()
                  )
                }
              >
                Fit
              </Button>
              <Button
                disabled={!scene}
                onClick={() => canvasApiRef.current?.zoomOut?.()}
              >
                −
              </Button>
              <Button
                disabled={!scene}
                onClick={() => canvasApiRef.current?.zoomIn?.()}
              >
                +
              </Button>
              <Button
                disabled={!scene}
                onClick={() => run('ddn.viewer.export', handleExportSvg)}
              >
                Export SVG
              </Button>
              <StatusBadge
                live
                status={
                  error ? 'error' : diagnosticsCount ? 'warning' : 'success'
                }
                label={
                  error ? 'Render failed' : `${diagnosticsCount} diagnostics`
                }
              />
            </>
          )}
        </Box>
      )}
      <Box
        sx={{
          position: 'relative',
          flex: 1,
          minHeight: presentation ? 120 : 0,
          overflow: presentation ? 'auto' : 'hidden',
        }}
      >
        {error && <EmptyState role="alert" message={error.message} />}
        {!error && !presentation && (
          <StudioTiledCanvas
            scene={scene}
            loadedTiles={loadedTiles}
            onRequestTiles={handleRequestTiles}
            selectedNodeId={selectedNodeId}
            onSelectNode={onSelectNode}
            onSelectMark={onSelectMark}
            selectedMark={selectedMark}
            editable={editable}
            onPinNode={onPinNode}
            canvasApiRef={canvasApiRef}
            ariaLabel="SBN diagram"
            {...(canvasMinHeight !== undefined ? {minHeight: canvasMinHeight} : {})}
          />
        )}
        {presentation && (
          <img
            alt="SBN diagram"
            src={svgDataUri || undefined}
            onLoad={(event) => setPictureWidth(event.currentTarget.naturalWidth)}
            style={{
              minWidth: Math.round(pictureWidth * SMALLEST_SCALE),
              maxWidth: '100%',
              display: error || !svgDataUri ? 'none' : 'block',
            }}
          />
        )}
        <ProgressOverlay message={loading ? 'Rendering SBN view' : ''} />
      </Box>
    </Box>
  );
}

DDNViewerSurface.propTypes = {
  files: PropTypes.object,
  snapshot: PropTypes.object,
  entry: PropTypes.string,
  view: PropTypes.string,
  projectId: PropTypes.string,
  designId: PropTypes.string,
  version: PropTypes.number,
  initialScene: PropTypes.object,
  client: PropTypes.object,
  presentation: PropTypes.bool,
  canvasMinHeight: PropTypes.number,
  compact: PropTypes.bool,
  viewSelection: PropTypes.bool,
  showViewSelector: PropTypes.bool,
  liveData: PropTypes.array,
  selectedNodeId: PropTypes.string,
  onSelectNode: PropTypes.func,
  onSelectMark: PropTypes.func,
  selectedMark: PropTypes.string,
  editable: PropTypes.bool,
  onPinNode: PropTypes.func,
  executeCommand: PropTypes.func,
  onExport: PropTypes.func,
  onReady: PropTypes.func,
  onError: PropTypes.func,
  onSelectionChange: PropTypes.func,
};
