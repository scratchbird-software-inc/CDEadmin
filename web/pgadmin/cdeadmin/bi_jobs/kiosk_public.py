##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The public side of the dashboard server (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12).

``/cdeadmin/kiosk/jobs/<publication_id>`` is a small page for a device; ``/view`` returns the picture, with the device token in a Bearer header.  The page is the same for
any id (it reveals nothing about a publication), reads the token from the URL *fragment* (which a browser never sends to the server, so it is in no log) and removes it from the
address bar.  Kiosk paths read and set no cookies, every failure is the same 404 (a 429 only after a valid token), nothing may frame the page, and the answer is a picture:
no rows, no column names, no SQL.  The page refreshes the picture at the interval the publication sets.
"""

from __future__ import annotations

import json
import secrets

from ..bi.embed_public import EmbedIsolation
from ..bi.embeds import EmbedDenied, EmbedRateLimited

BLUEPRINT_NAME = 'cdeadmin_bi_job_kiosk'
PREFIX = '/cdeadmin/kiosk/jobs'
NOT_FOUND = '{"success":0,"errormsg":"Not found"}'
JSON_CSP = "default-src 'none'; frame-ancestors 'none'"

SHELL = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Dashboard</title>
<style nonce="%(n)s">html,body{margin:0;height:100%%;background:#0f172a;color:#e2e8f0;font:14px system-ui,sans-serif}img{display:block;max-width:100%%;max-height:100vh;margin:0 auto}
#note{position:fixed;left:8px;bottom:6px;font-size:12px;opacity:.7}#note.err{color:#fca5a5}</style></head>
<body><img id="pic" alt="Dashboard"><div id="note" role="status" aria-live="polite">Loading...</div>
<script nonce="%(n)s">(function(){'use strict';
var token=(location.hash.match(/token=([^&]+)/)||[])[1]||'',pic=document.getElementById('pic'),note=document.getElementById('note'),wait=60;
history.replaceState(null,'',location.pathname);
function load(){fetch(location.pathname.replace(/\/$/,'')+'/view',{headers:{Authorization:'Bearer '+token},credentials:'omit',cache:'no-store'})
.then(function(r){if(!r.ok)throw new Error('unavailable');return r.json();})
.then(function(j){pic.src='data:image/svg+xml;base64,'+btoa(unescape(encodeURIComponent(j.data.svg)));wait=Math.max(10,j.data.refresh||60);
note.className='';note.textContent=j.data.stale?'The data is not up to date.':'';document.title=j.data.title||'Dashboard';})
.catch(function(){note.className='err';note.textContent='Not available. Trying again.';wait=Math.min(300,wait*2);})
.then(function(){setTimeout(load,wait*1000);});}
load();})();</script></body></html>'''


def _bearer(request) -> str:
    scheme, _space, token = request.headers.get('Authorization', '').partition(' ')
    return token if scheme == 'Bearer' and token and ' ' not in token else ''


def register(app, service_for):
    """Register the blueprint and the cookie isolation layer (idempotent).  ``service_for()`` returns the publication service of the current request."""
    from flask import Blueprint, Response, jsonify, request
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
        response.cdeadmin_own_security_headers = True
        return response

    def refuse(status=404, **extra):
        return finish(Response(NOT_FOUND if status == 404 else json.dumps({'success': 0, **extra}), status=status, mimetype='application/json'))

    @api.route('/<publication_id>', methods=['GET'], provide_automatic_options=False)
    def page(publication_id):
        nonce = secrets.token_urlsafe(16)
        csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; img-src data:; connect-src 'self'; base-uri 'none'; "
               "form-action 'none'; frame-ancestors 'none'")
        return finish(Response(SHELL % {'n': nonce}, mimetype='text/html'), csp)

    @api.route('/<publication_id>/view', methods=['GET'], provide_automatic_options=False)
    def view(publication_id):
        service = service_for()
        try:
            service.admit_ip(request.remote_addr)
            session = service.authenticate(_bearer(request), publication_id)
            return finish(jsonify(success=1, data=service.view(session)))
        except EmbedRateLimited as exc:
            response = refuse(429, error='rate_limited')
            response.headers['Retry-After'] = str(exc.retry_after)
            return response
        except EmbedDenied:
            return refuse(404)
        except Exception as exc:
            app.logger.error('kiosk request failed (%s)', type(exc).__name__)
            return refuse(500, error='failed')

    app.register_blueprint(api)
    if not getattr(app, '_cdeadmin_job_kiosk_isolation', False):
        app.wsgi_app = EmbedIsolation(app.wsgi_app, PREFIX + '/')
        app._cdeadmin_job_kiosk_isolation = True
    return api
