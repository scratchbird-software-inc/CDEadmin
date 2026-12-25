"""Serve the declarative UI descriptors to the browser.

The descriptor folder (schemas, family skeletons and one folder per engine)
is the single source for what the shell renders; see
``docs/en_US/ui_unified_design.rst`` section 8 and ``README.md`` beside this
file. This module loads the folder once, resolves each engine form against
its family skeleton (tab order, grid column defaults, required tabs) and
exposes the result over ``/cdeadmin/api/ui/descriptors/<engine>``.

Nothing here knows about any engine; the engine folder does.
"""
from __future__ import annotations

import copy
import json
import re
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_EXTENSION_KEY = 'cdeadmin_ui_descriptors'
_VERSION_PART = re.compile(r'\d+')
SHELL_PRIMITIVES = (
    'sql_preview', 'data_grid', 'readonly_grid', 'readonly_groups', 'privileges',
)


class UIDescriptorError(RuntimeError):
    """A descriptor file is missing or malformed."""


_TEXT_CACHE = {}
_SHARED = {}
_SHARED_GUARD = threading.Lock()


def _stamp(paths):
    """Size and modification time of each file; a missing file counts as absent."""
    rows = []
    for path in paths:
        try:
            status = path.stat()
        except FileNotFoundError:
            continue
        rows.append((str(path), status.st_mtime_ns, status.st_size))
    return tuple(rows)


def _descriptor_text(path: Path):
    """The file's text, read again only when its size or modification time changes.

    One request resolves many forms and each resolution read several descriptor files from disk (a MariaDB dashboard
    read about 2,500 files). The text is cached, not the parsed value, so every caller still gets its own object.
    """
    status = path.stat()  # raises FileNotFoundError, as reading would
    stamp = (status.st_mtime_ns, status.st_size)
    cached = _TEXT_CACHE.get(path)
    if cached is None or cached[0] != stamp:
        cached = (stamp, path.read_text())
        _TEXT_CACHE[path] = cached
    return cached[1]


def _load_json(path: Path):
    try:
        return json.loads(_descriptor_text(path))
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as exc:
        raise UIDescriptorError(f'{path.relative_to(ROOT)}: {exc}') from exc


def _version_tuple(text):
    if not text:
        return ()
    return tuple(int(part) for part in _VERSION_PART.findall(str(text))[:4])


def version_gate_state(gate, observed_version):
    """Return (available, reason) for a field/operation version gate."""
    if not gate:
        return True, None
    observed = _version_tuple(observed_version)
    if not observed:
        return True, None
    minimum = _version_tuple(gate.get('minimum'))
    maximum = _version_tuple(gate.get('maximum_exclusive'))
    if minimum and observed < minimum:
        return False, gate.get('reason') or f"Requires version {gate['minimum']} or later"
    if maximum and observed >= maximum:
        return False, gate.get('reason') or f"Removed in version {gate['maximum_exclusive']}"
    return True, None


def engine_object_key(resource_kind: str) -> str:
    """Bundle key of the Engine-object form that edits one resource kind.

    Owner direction 2026-10-29 (ui_unified_design.rst decision 15): kinds
    that fit no family get their own form, so several can coexist.
    """
    return f'engine_object:{resource_kind}'


def form_key(form: dict) -> str:
    """Bundle key for a form: its family, or engine_object:<kind>."""
    if form.get('family') == 'engine_object':
        kinds = form.get('resource_kinds') or []
        if len(kinds) != 1:
            raise UIDescriptorError(
                f"{form.get('engine')}: an engine-object form edits "
                'exactly one resource kind')
        return engine_object_key(kinds[0])
    return form['family']


class UIDescriptorService:
    """Loads and resolves the descriptor folder; safe to share per app."""

    def __init__(self, root: Path = ROOT):
        self.root = root
        # Many callers construct a service per call. Instances over the same folder share what was loaded, so a
        # request resolves each engine once; every use checks the files' size and modification time, so an edited
        # descriptor is read again (a MariaDB catalog request built the same bundle 54 times, 1.1 s).
        with _SHARED_GUARD:
            shared = _SHARED.setdefault(str(root), {'lock': threading.RLock(), 'families': None, 'engines': {}})
        self._shared = shared
        self._lock = shared['lock']

    def _family_stamp(self):
        return _stamp(sorted((self.root / 'families').glob('*.family.json')))

    # -- loading -----------------------------------------------------------
    def families(self) -> dict:
        with self._lock:
            stamp = self._family_stamp()
            cached = self._shared['families']
            if cached is None or cached[0] != stamp:
                families = {}
                for path in sorted((self.root / 'families').glob('*.family.json')):
                    doc = _load_json(path)
                    families[doc['family']] = doc
                cached = self._shared['families'] = (stamp, families)
            return cached[1]

    def keybindings(self) -> dict:
        """The shared, engine-neutral default key table (keybindings.json); re-read when the file changes."""
        path = self.root / 'keybindings.json'
        stamp = _stamp([path])
        with self._lock:
            cached = self._shared.get('keybindings')
            if cached is None or cached[0] != stamp:
                doc = _load_json(path)
                if not isinstance(doc, dict) or doc.get('schema') != 'cdeadmin.keybindings.v1':
                    raise UIDescriptorError('keybindings.json is missing or has the wrong schema')
                cached = self._shared['keybindings'] = (stamp, doc)
            return cached[1]

    def engine_ids(self) -> list[str]:
        return sorted(
            p.name for p in self.root.iterdir()
            if p.is_dir() and p.name not in ('schema', 'families', '__pycache__')
            and (p / 'capabilities.json').exists()
        )

    def engine(self, engine_id: str) -> dict:
        """Return the resolved bundle for one engine (cached)."""
        with self._lock:
            folder = self.root / engine_id
            stamp = (self._family_stamp(), _stamp(sorted(folder.glob('*.json')) + sorted((folder / 'forms').glob('*.form.json'))))
            cached = self._shared['engines'].get(engine_id)
            if cached is not None and cached[0] == stamp:
                return cached[1]
            if not (folder / 'capabilities.json').exists():
                raise UIDescriptorError(f'no UI descriptors for engine {engine_id!r}')
            bundle = {
                'schema': 'cdeadmin.ui-bundle.v1',
                'engine': engine_id,
                'capabilities': _load_json(folder / 'capabilities.json'),
                'operations': (_load_json(folder / 'operations.json') or {}).get('operations', []),
                'navigator': _load_json(folder / 'navigator.json') or {},
                'omitted_families': (_load_json(folder / 'omitted_families.json') or {}).get('omitted', []),
                'options': _load_json(folder / 'options.json') or {'dialect': {}, 'catalog': {}},
                'tools': (_load_json(folder / 'tools.json') or {}).get('tools', []),
                # Decision 21: principals and grants the Security Manager offers.
                'security': _load_json(folder / 'security.json') or {},
                # Decision 22: the text shown for each reason code a refusal can carry.
                'refusals': {row['code']: row['message']
                             for row in (_load_json(folder / 'refusals.json') or {}).get('refusals', [])},
                'forms': {},
            }
            for path in sorted((folder / 'forms').glob('*.form.json')):
                form = _load_json(path)
                bundle['forms'][form_key(form)] = self._resolve_form(form)
            bundle['kinds'] = self._kind_index(bundle)
            self._shared['engines'][engine_id] = (stamp, bundle)
            return bundle

    def refusal_messages(self, engine_id) -> dict:
        """The engine's text for each refusal reason code; empty for an engine with no catalog."""
        try:
            return dict(self.engine(engine_id).get('refusals') or {})
        except UIDescriptorError:
            return {}

    def invalidate(self):
        with self._lock:
            self._shared['families'] = None
            self._shared['engines'].clear()

    # -- resolution --------------------------------------------------------
    def _resolve_form(self, form: dict) -> dict:
        """Merge a family skeleton with an engine form into render order."""
        family = self.families().get(form['family'])
        if family is None:
            raise UIDescriptorError(f"{form['engine']}/{form['family']}: unknown family")
        omitted = {row['tab']: row['reason'] for row in form.get('omitted_tabs', [])}
        skeleton_by_tab = {tab['tab']: tab for tab in family['tabs']}
        fields_by_tab: dict[str, list] = {}
        for field in form.get('fields', []):
            fields_by_tab.setdefault(field.get('tab') or family['tabs'][0]['tab'], []).append(field)
        tabs = []
        for tab in family['tabs']:
            name = tab['tab']
            fields = fields_by_tab.get(name, [])
            shell_tab = tab['primitive'] in SHELL_PRIMITIVES
            if not fields and not shell_tab:
                continue  # engine has nothing for it (an omitted or empty tab)
            if name in omitted:
                continue
            title = form.get('engine_tab_title') if name == 'Engine' else name
            tabs.append({
                'tab': name,
                'title': title or name,
                'primitive': tab['primitive'],
                'required': bool(tab.get('required')),
                'fields': fields,
                'grid_columns': tab.get('grid_columns', []),
                'nested': tab.get('nested', []),
                'notes': tab.get('notes'),
            })
        resolved = copy.deepcopy(form)
        resolved['tabs'] = tabs
        resolved['family_title'] = family.get('title', form['family'].capitalize())
        resolved['family_tabs'] = [tab['tab'] for tab in family['tabs']]
        resolved['missing_required_tabs'] = [
            tab['tab'] for tab in family['tabs']
            if tab.get('required') and tab['tab'] not in {t['tab'] for t in tabs}
            and tab['tab'] not in omitted and tab['primitive'] != 'sql_preview'
        ]
        return resolved

    @staticmethod
    def _kind_index(bundle: dict) -> dict:
        kinds = {}
        ops_by_kind: dict[str, list] = {}
        for op in bundle['operations']:
            ops_by_kind.setdefault(op['resource_kind'], []).append(op)
        for kind in bundle['capabilities'].get('kinds', []):
            family = kind['family']
            form = bundle['forms'].get(
                engine_object_key(kind['resource_kind'])
                if family == 'engine_object' else family)
            kinds[kind['resource_kind']] = {
                'resource_kind': kind['resource_kind'],
                'family': family,
                'variant': kind.get('variant'),
                'title': kind.get('title'),
                'form_status': form.get('status') if form else None,
                'tier1': [op['operation_id'] for op in kind.get('operations', [])],
                'operations': ops_by_kind.get(kind['resource_kind'], []),
            }
        return kinds

    # -- per-connection view -------------------------------------------------
    def resolve_for_version(self, engine_id: str, observed_version: str | None) -> dict:
        """Copy of the bundle with version gates evaluated for a connection.

        Gated fields and operations are kept, with ``available`` and
        ``unavailable_reason`` set, so the shell disables rather than hides.
        """
        bundle = copy.deepcopy(self.engine(engine_id))

        def mark(item):
            available, reason = version_gate_state(item.get('version'), observed_version)
            item['available'] = available
            if reason:
                item['unavailable_reason'] = reason
            for column in item.get('columns', []) or []:
                mark(column)
            mark_values(item.get('options'))

        def mark_values(values):
            # Option values carry their own gates (schema: options and
            # field options); plain string values have none.
            for value in values or []:
                if isinstance(value, dict) and 'version' in value:
                    available, reason = version_gate_state(
                        value['version'], observed_version)
                    value['available'] = available
                    if reason:
                        value['unavailable_reason'] = reason

        for form in bundle['forms'].values():
            for tab in form['tabs']:
                for field in tab['fields']:
                    mark(field)
        for op in bundle['operations']:
            mark(op)
            for field in op.get('fields', []):
                mark(field)
        for kind in bundle['capabilities'].get('kinds', []):
            for op in kind.get('operations', []):
                if isinstance(op, dict) and 'version' in op:
                    available, reason = version_gate_state(
                        op['version'], observed_version)
                    op['available'] = available
                    if reason:
                        op['unavailable_reason'] = reason
        for values in bundle['options'].get('dialect', {}).values():
            if isinstance(values, dict):
                for nested in values.values():
                    mark_values(nested)
            else:
                mark_values(values)
        bundle['observed_version'] = observed_version
        return bundle


def init_app(app) -> UIDescriptorService:
    existing = app.extensions.get(APP_EXTENSION_KEY)
    if existing is not None:
        return existing
    service = UIDescriptorService()
    app.extensions[APP_EXTENSION_KEY] = service

    from flask import Blueprint, jsonify, request
    from pgadmin.user_login_check import pga_login_required

    api = Blueprint('cdeadmin_ui_descriptors', __name__)

    @api.route('/cdeadmin/api/ui/descriptors', methods=['GET'])
    @pga_login_required
    def list_engines():
        return jsonify(success=1, data={
            'engines': service.engine_ids(),
            'families': list(service.families()),
        })

    @api.route('/cdeadmin/api/ui/keybindings', methods=['GET'])
    @pga_login_required
    def keybindings():
        try:
            data = service.keybindings()
        except UIDescriptorError as exc:
            return jsonify(success=0, errormsg=str(exc)), 404
        response = jsonify(success=1, data=data)
        response.headers['Cache-Control'] = 'no-store' if app.debug else 'private, max-age=300'
        return response

    @api.route('/cdeadmin/api/ui/descriptors/<engine_id>', methods=['GET'])
    @pga_login_required
    def engine_bundle(engine_id):
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,40}', engine_id):
            return jsonify(success=0, errormsg='Invalid engine'), 400
        try:
            if request.args.get('version'):
                data = service.resolve_for_version(engine_id, request.args.get('version'))
            else:
                data = service.engine(engine_id)
        except UIDescriptorError as exc:
            return jsonify(success=0, errormsg=str(exc)), 404
        response = jsonify(success=1, data=data)
        response.headers['Cache-Control'] = 'no-store' if app.debug else 'private, max-age=300'
        return response

    app.register_blueprint(api)
    return service


def service_for_app(app) -> UIDescriptorService:
    try:
        return app.extensions[APP_EXTENSION_KEY]
    except (AttributeError, KeyError) as exc:
        raise UIDescriptorError('UI descriptor service is not initialized') from exc


__all__ = ('UIDescriptorService', 'UIDescriptorError', 'init_app',
           'service_for_app', 'version_gate_state')
