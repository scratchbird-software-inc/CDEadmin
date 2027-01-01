##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Diagrams the browser holds but has not saved: drawn here from all their files, then handed out a tile at a time.

The browser sends its files once and gets a ``scene`` name with the first tiles. It asks for the other tiles by that name, so a large diagram is not sent again
for each batch. A name belongs to the person who asked, and is forgotten when the scene has to make room for others; the browser then sends its files again.

How much memory a diagram may take is the person's own setting (Preferences, Diagrams). There is no limit on the number of elements."""

from __future__ import annotations

from collections import OrderedDict
import secrets
import threading
from typing import Any, Mapping

from .service import DesignStoreError
from .studio_scene_engine import GLOBAL_ROBIN_SCENE_CACHE, compile_studio_scene, render_scene_to_svg, slice_scene_response

MEBIBYTE = 1024 * 1024
HOST_MEMORY = 1024                  # MiB, the default of the setting
BROWSER_MEMORY = 256
TAKEN_PER_BYTE = 30                 # measured: drawing takes about 27 times the size of the text
HANDLES = 4000


class DiagramTooLarge(DesignStoreError):
    """The diagram needs more memory than the person's setting allows."""

    status_code = 413
    code = 'diagram_memory'


class SceneForgotten(DesignStoreError):
    """The scene is no longer held; the browser sends the files again."""

    status_code = 410
    code = 'scene_forgotten'


def memory_setting(name: str, default: int) -> int:
    """A diagram memory setting of the person asking, in MiB."""
    try:
        from pgadmin.utils.preferences import Preferences
        preference = Preferences.module('misc').preference(name)
        value = int(preference.get()) if preference is not None else default
    except Exception:  # noqa: BLE001 - outside a signed-in request there are no preferences
        return default
    return value if value > 0 else default


def check_memory(size: int) -> None:
    """Refuse a diagram of ``size`` bytes of text that would need more memory than the setting, before any work is done on it."""
    allowed = memory_setting('diagram_host_memory', HOST_MEMORY)
    GLOBAL_ROBIN_SCENE_CACHE.at_least(allowed * MEBIBYTE // 2)
    needed = size * TAKEN_PER_BYTE // MEBIBYTE
    if needed > allowed:
        raise DiagramTooLarge(f'This diagram needs about {needed} MiB of memory to draw, and your setting allows {allowed} MiB. '
                              'You can raise it in Preferences, under Diagrams.')


class SceneNames:
    """The names given out for scenes: whose each one is, and where the scene is in the cache."""

    def __init__(self, most: int = HANDLES) -> None:
        self._most = most
        self._held: OrderedDict[str, tuple[Any, tuple[str, str, int]]] = OrderedDict()
        self._lock = threading.Lock()

    def give(self, owner: Any, scene: dict[str, Any], cached: bool) -> str:
        name = secrets.token_urlsafe(18)
        key = (scene['ddn_sha256'] if cached else 'scene:' + name, scene['view_id'], scene['tile_size'])
        if not cached or GLOBAL_ROBIN_SCENE_CACHE.get(*key) is not scene:
            GLOBAL_ROBIN_SCENE_CACHE.put(*key, scene)
        with self._lock:
            self._held[name] = (owner, key)
            while len(self._held) > self._most:
                self._held.popitem(last=False)
        return name

    def find(self, owner: Any, name: str) -> dict[str, Any]:
        with self._lock:
            held = self._held.get(name)
            if held is not None:
                self._held.move_to_end(name)
        scene = GLOBAL_ROBIN_SCENE_CACHE.get(*held[1]) if held is not None and held[0] == owner else None
        if scene is None:
            raise SceneForgotten('This diagram is no longer held by the server. Send it again.')
        return scene


SCENE_NAMES = SceneNames()


def _coords(value: Any) -> list[str] | None:
    if isinstance(value, str):
        value = value.split(',')
    found = [str(c).strip() for c in value if str(c).strip()] if isinstance(value, list) else []
    return found or None


def _long(text: str) -> str:
    """The text with its short form written out; a text with a mistake stays as it is, and drawing it reports the mistake."""
    from ..ddn_render import parse, short_form
    try:
        return short_form.expanded(text)
    except parse.DDNParseError:
        return text


def _source(body: Mapping[str, Any]) -> tuple[str, str | None, list[dict[str, Any]], dict[str, list[dict[str, str]]]]:
    """The one text to draw, the view asked for, what is wrong with the included files, and the views of each file."""
    from ..ddn_render import include
    from ..workspace.sbn_format import upgrade, upgrade_workspace
    from .ddn_elements import workspace_to_ddn_text
    from .studio_scene_engine import fast_scan_ddn

    given = body.get('workspace') or body.get('ddn_text') or ''
    view = body.get('view_id') or body.get('view')
    if isinstance(given, dict) and 'files' not in given:
        given = {'files': given}
    elif not given and isinstance(body.get('files'), dict):
        given = {'files': body['files'], 'entry': body.get('entry')}
    if isinstance(given, str) and given:
        check_memory(len(given))
        return upgrade(given), view, [], {}
    if not isinstance(given, dict) or not isinstance(given.get('files'), dict):
        text, _entry, found = workspace_to_ddn_text(given)
        return text, view or found, [], {}
    files = {str(name): str(text or '') for name, text in given['files'].items()}
    if not files:
        raise DesignStoreError('SBN files map must not be empty')
    check_memory(sum(len(text) for text in files.values()))
    entry = given.get('entry') or body.get('entry')
    renamed = upgrade_workspace({'files': files, 'entry': entry or next(iter(files))})
    files, entry = renamed['files'], renamed['entry']
    if entry not in files:
        entry = next(iter(files))
    text, missing = include.merged(files, entry)
    views = {name: [{'id': v['id'], 'name': v.get('title') or v['id']} for v in fast_scan_ddn(_long(source))['views']] for name, source in files.items()}
    return text, view or given.get('view'), missing, views


def unsaved_scene(body: Mapping[str, Any], owner: Any) -> dict[str, Any]:
    """The answer to one request of the browser: a diagram's first tiles, or more tiles of a scene it already has the name of."""
    move = body.get('place')
    if isinstance(move, dict):                                     # the person moved an element: change the text, and answer with it and the new drawing
        from ..workspace.diagram_edit import place
        given = body['workspace'] if isinstance(body.get('workspace'), dict) else body
        held = {key: given.get(key) for key in ('files', 'entry', 'view')}
        check_memory(sum(len(str(text)) for text in held['files'].values()) if isinstance(held['files'], dict) else 0)
        try:
            moved = place({'format': 'ddn-source-workspace@1', **held}, str(move.get('target') or ''), float(move.get('dx') or 0), float(move.get('dy') or 0))
        except (TypeError, ValueError) as error:
            raise DesignStoreError(str(error)) from None
        return {**unsaved_scene({'workspace': moved, 'include_svg': body.get('include_svg')}, owner), 'files': moved['files']}
    coords = _coords(body.get('coords'))
    if body.get('scene'):
        scene = SCENE_NAMES.find(owner, str(body['scene']))
        if body.get('include_svg'):
            return {'view_id': scene['view_id'], 'svg': render_scene_to_svg(scene)}
        return slice_scene_response(scene, coords=coords or [])
    text, view, missing, views = _source(body)
    pins = body.get('pinned_positions')
    scene = compile_studio_scene(text, view_id=view, pinned_positions=pins, tile_size=int(body.get('tile_size') or 1024))
    answer = slice_scene_response(scene, coords=coords)
    answer['scene'] = SCENE_NAMES.give(owner, scene, cached=not pins)
    if coords is None:
        answer['diagnostics'] = [*missing, *answer['diagnostics']]
        answer['file_views'] = views
        answer['browser_memory'] = memory_setting('diagram_browser_memory', BROWSER_MEMORY)
    if body.get('include_svg'):
        answer['svg'] = render_scene_to_svg(scene)
    return answer
