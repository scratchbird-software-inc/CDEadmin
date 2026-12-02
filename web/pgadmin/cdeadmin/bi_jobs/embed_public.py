##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The public side of job embeds (docs/ANALYTICS_MODULE.md AN-DLV-08, AN-DLV-10, AD-5: no public links).

Three routes under ``/cdeadmin/embed/jobs/<embed_id>``: ``frame`` (a small page that shows the picture), ``view`` (the picture, as JSON) and ``export`` (a file,
when downloads are allowed).  Every one needs a signed token.  Embed paths neither read nor set cookies; every answer carries no-store and a strict content
security policy; ``frame-ancestors`` is exactly the embed's allowed origins; a failure is always the same 404 with no detail (a 429 only after a valid
token, a 400 for a request outside the declared parameters).  The page is the only script, and it only paints the picture the host drew.
"""

from __future__ import annotations

import json
import secrets
from html import escape

from ..bi.embed_models import frame_ancestors
from ..bi.embeds import EmbedDenied, EmbedInvalid, EmbedRateLimited
from ..bi.embed_public import EmbedIsolation

BLUEPRINT_NAME = 'cdeadmin_bi_job_embed'
PREFIX = '/cdeadmin/embed/jobs'
NOT_FOUND = '{"success":0,"errormsg":"Not found"}'
JSON_CSP = "default-src 'none'; frame-ancestors 'none'"
MAX_FILTER_BYTES = 4096

SHELL_CSS = ('body{margin:0;padding:8px;font:14px/1.4 system-ui,sans-serif}body[data-theme=dark]{background:#0f172a;color:#e2e8f0}'
             'img{max-width:100%;height:auto;display:block}.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end;margin:0 0 8px}'
             '.bar label{display:grid;gap:2px;font-size:12px}.note{font-size:12px;opacity:.7}.err{color:#b3261e}')

SHELL_JS = r'''
(function () {
  'use strict';
  var root = document.getElementById('root'), params = new URLSearchParams(location.search), token = params.get('token') || '';
  var editable = JSON.parse(document.body.getAttribute('data-editable') || '[]'), base = location.pathname.replace(/\/frame$/, ''), first = true;
  history.replaceState(null, '', location.pathname);                       // the token does not stay in the address bar or the history
  var bar = document.createElement('div'), img = document.createElement('img'), note = document.createElement('div'), inputs = {};
  bar.className = 'bar'; note.className = 'note'; img.alt = document.title;
  editable.forEach(function (name) {
    var label = document.createElement('label'), input = document.createElement('input');
    label.textContent = name; input.type = 'text'; input.setAttribute('aria-label', name); inputs[name] = input; label.appendChild(input); bar.appendChild(label);
  });
  if (editable.length) {
    var go = document.createElement('button'); go.type = 'button'; go.textContent = 'Apply'; go.onclick = load; bar.appendChild(go);
  }
  root.textContent = ''; root.appendChild(bar); root.appendChild(img); root.appendChild(note);
  function load() {
    var filters = {};
    Object.keys(inputs).forEach(function (k) { if (inputs[k].value !== '') filters[k] = inputs[k].value; });
    var url = base + '/view?filters=' + encodeURIComponent(JSON.stringify(filters)) + (first ? '&first=1' : '');
    fetch(url, {headers: {Authorization: 'Bearer ' + token}, credentials: 'omit', cache: 'no-store'}).then(function (r) {
      if (!r.ok) throw new Error('unavailable');
      return r.json();
    }).then(function (j) {
      first = false;
      img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(j.data.svg)));
      note.textContent = j.data.stale ? 'The data is not up to date.' : '';
    }).catch(function () { note.className = 'note err'; note.textContent = 'This content is not available.'; });
  }
  load();
})();
'''


def shell_page(session, nonce: str) -> str:
    display = session.definition['display']
    editable = [p['id'] for p in session.definition['parameters'] if p['mode'] == 'editable']
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="referrer" content="no-referrer"><title>Embedded content</title>'
            f'<style nonce="{nonce}">{SHELL_CSS}</style></head>'
            f'<body data-theme="{escape(display["theme"])}" data-editable="{escape(json.dumps(editable))}">'
            '<div id="root" role="main" aria-live="polite">Loading...</div><noscript>JavaScript is required to show this content.</noscript>'
            f'<script nonce="{nonce}">{SHELL_JS}</script></body></html>')


def _bearer(request) -> str:
    scheme, _space, token = request.headers.get('Authorization', '').partition(' ')
    return token if scheme == 'Bearer' and token and ' ' not in token else ''


def register(app, service_for):
    """Register the blueprint and the cookie isolation layer (idempotent).  ``service_for()`` returns the embed service of the current request."""
    from flask import Blueprint, Response, request
    if BLUEPRINT_NAME in app.blueprints:
        return app.blueprints[BLUEPRINT_NAME]
    api = Blueprint(BLUEPRINT_NAME, __name__, url_prefix=PREFIX)

    def finish(response, csp=None):
        h = response.headers
        h['Cache-Control'], h['Pragma'] = 'no-store', 'no-cache'
        h['X-Content-Type-Options'], h['Referrer-Policy'] = 'nosniff', 'no-referrer'
        h['Cross-Origin-Resource-Policy'], h['X-Robots-Tag'] = 'same-origin', 'noindex, nofollow'
        h['Content-Security-Policy'] = csp or JSON_CSP
        h.pop('X-Frame-Options', None)
        for name in [k for k in h.keys() if k.lower().startswith('access-control-')]:
            del h[name]
        response.cdeadmin_own_security_headers = True                # the application's own security headers must not replace the policy above
        return response

    def refuse(status=404, **extra):
        return finish(Response(NOT_FOUND if status == 404 else json.dumps({'success': 0, **extra}), status=status, mimetype='application/json'))

    def filters():
        raw = request.args.get('filters', '')
        if len(raw) > MAX_FILTER_BYTES:
            raise EmbedInvalid('invalid_request')
        try:
            value = json.loads(raw) if raw else {}
        except ValueError:
            raise EmbedInvalid('invalid_request') from None
        if not isinstance(value, dict):
            raise EmbedInvalid('invalid_request')
        return value

    def guard(embed_id, handler, *, use='continue', in_query=False):
        service = service_for()
        try:
            service.admit_ip(request.remote_addr)
            session = service.authenticate(request.args.get('token', '') if in_query else _bearer(request), embed_id, use=use)
            return handler(service, session)
        except EmbedRateLimited as exc:
            response = refuse(429, error='rate_limited')
            response.headers['Retry-After'] = str(exc.retry_after)
            return response
        except EmbedInvalid as exc:
            return refuse(400, error=exc.code)
        except EmbedDenied:
            return refuse(404)
        except Exception as exc:                                    # never an error page with detail
            app.logger.error('embedded request failed (%s)', type(exc).__name__)
            return refuse(500, error='failed')

    @api.route('/<embed_id>/frame', methods=['GET'], provide_automatic_options=False)
    def frame(embed_id):
        def handler(_service, session):
            nonce = secrets.token_urlsafe(16)
            csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; img-src data:; connect-src 'self'; base-uri 'none'; "
                   f"form-action 'none'; frame-ancestors {frame_ancestors(session.definition)}")
            return finish(Response(shell_page(session, nonce), mimetype='text/html'), csp)
        return guard(embed_id, handler, use='open', in_query=True)

    @api.route('/<embed_id>/view', methods=['GET'], provide_automatic_options=False)
    def view(embed_id):
        def handler(service, session):
            from flask import jsonify
            out = service.view(session, filters())
            return finish(jsonify(success=1, data={k: out[k] for k in ('svg', 'title', 'stale')}))      # the picture only: no rows, no SQL, no names of columns
        return guard(embed_id, handler, use='consume' if request.args.get('first') == '1' else 'continue')

    @api.route('/<embed_id>/export', methods=['GET'], provide_automatic_options=False)
    def export(embed_id):
        def handler(service, session):
            from flask import jsonify
            return finish(jsonify(success=1, data=service.export(session, request.args.get('format', ''), filters())))
        return guard(embed_id, handler)

    app.register_blueprint(api)
    if not getattr(app, '_cdeadmin_job_embed_isolation', False):
        app.wsgi_app = EmbedIsolation(app.wsgi_app, PREFIX + '/')
        app._cdeadmin_job_embed_isolation = True
    return api
