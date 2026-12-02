##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The one place the server opens a connection to a model provider.

The address is resolved once and every answer must be public, unless the administrator listed the host as private (a local model); the connection goes to that resolved address and TLS names the
original host; redirects are never followed; the answer is size-limited; nothing here logs a header or a body.  ``resolver`` and ``connect`` are constructor arguments so a test can point it at
a local receiver without weakening the check.
"""

from __future__ import annotations

import http.client
import socket
import ssl
from typing import Callable

from ...bi.webhook import public_address

MAX_RESPONSE_BYTES = 512 * 1024


class AiTransportError(RuntimeError):
    """The call could not be made or did not complete.  ``code`` is stable and safe to show."""

    def __init__(self, code: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code


class AiTransport:
    def __init__(self, *, resolver: Callable | None = None, connect: Callable | None = None):
        self.resolver = resolver or socket.getaddrinfo
        self.connect = connect or self._connect

    @staticmethod
    def _connect(scheme: str, address: str, port: int, host: str, timeout: float):
        if scheme == 'https':
            context = ssl.create_default_context()

            class Pinned(http.client.HTTPSConnection):
                def connect(self_inner):  # noqa: N805
                    self_inner.sock = context.wrap_socket(socket.create_connection((address, port), timeout), server_hostname=host)
            return Pinned(host, port, timeout=timeout, context=context)

        class PlainPinned(http.client.HTTPConnection):
            def connect(self_inner):  # noqa: N805
                self_inner.sock = socket.create_connection((address, port), timeout)
        return PlainPinned(host, port, timeout=timeout)

    def resolve(self, host: str, port: int, allow_private: bool) -> str:
        try:
            answers = self.resolver(host, port, type=socket.SOCK_STREAM)
        except OSError:
            raise AiTransportError('dns_failed', 'the provider host did not resolve') from None
        addresses = [a[4][0] for a in answers]
        if not addresses:
            raise AiTransportError('dns_failed', 'the provider host did not resolve')
        if not allow_private and any(public_address(a) is None for a in addresses):
            raise AiTransportError('address_refused', 'the provider host resolves to a non-public address')
        return addresses[0]

    def post(self, *, scheme: str, host: str, port: int, path: str, headers: dict, body: bytes, timeout: float, allow_private: bool = False) -> tuple[int, bytes]:
        address = self.resolve(host, port, allow_private)
        connection = self.connect(scheme, address, port, host, timeout)
        try:
            connection.request('POST', path, body=body, headers=headers)
            response = connection.getresponse()
            data = response.read(MAX_RESPONSE_BYTES + 1)
        except (OSError, http.client.HTTPException):
            raise AiTransportError('transport_failed', 'the provider did not answer') from None
        finally:
            connection.close()
        if 300 <= response.status < 400:
            raise AiTransportError('redirect_refused', 'the provider answered with a redirect, which is not followed')
        if len(data) > MAX_RESPONSE_BYTES:
            raise AiTransportError('response_too_large', 'the provider answer is too large')
        return response.status, data
