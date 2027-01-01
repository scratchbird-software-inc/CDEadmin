##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The native part of the drawing code, when it has been built (``tools/development/drawing_kernel.py``).

Every function here has the same work in Python beside its caller, with the same result; ``None`` tells the caller to use that. The library is called without the
interpreter lock, so other requests go on while a large diagram is routed. ``STUDIO_DRAWING_KERNEL=off`` leaves it out (the tests compare the two)."""

from __future__ import annotations

import ctypes
import os
import threading
import weakref
from pathlib import Path
from typing import Optional, Sequence

VERSION = 2
_lock = threading.Lock()
_state: dict[str, object] = {}


def _load() -> Optional[ctypes.CDLL]:
    for path in sorted((Path(__file__).parent / 'native').glob('studio_drawing_kernel.*')):
        if path.suffix not in ('.so', '.dll', '.dylib'):
            continue
        try:
            library = ctypes.CDLL(str(path))
            library.studio_kernel_version.restype = ctypes.c_int32
            if library.studio_kernel_version() != VERSION:
                continue
        except (OSError, AttributeError):                       # built for another system, or an older one: the Python code does the work
            continue
        number, whole = ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_int32)
        library.studio_route.restype = whole
        library.studio_route.argtypes = [ctypes.c_int32, number, ctypes.c_int32, number, ctypes.c_int32, number, ctypes.c_int32, whole, number, whole, ctypes.c_double,
                                         ctypes.c_double, ctypes.POINTER(ctypes.c_int64)]
        library.studio_release.restype = None
        library.studio_release.argtypes = [whole]
        library.studio_drawn_new.restype = ctypes.c_void_p
        library.studio_drawn_new.argtypes = []
        library.studio_drawn_set.restype = library.studio_drawn_crossings.restype = ctypes.c_int32
        library.studio_drawn_set.argtypes = [ctypes.c_void_p, ctypes.c_int32, number, ctypes.c_int32]
        library.studio_drawn_crossings.argtypes = [ctypes.c_void_p, number, ctypes.c_int32, whole, ctypes.c_int32]
        library.studio_drawn_release.restype = None
        library.studio_drawn_release.argtypes = [ctypes.c_void_p]
        return library
    return None


def library() -> Optional[ctypes.CDLL]:
    if os.environ.get('STUDIO_DRAWING_KERNEL') == 'off':
        return None
    with _lock:
        if 'library' not in _state:
            _state['library'] = _load()
        return _state['library']                                # type: ignore[return-value]


def _numbers(values: Sequence[float]) -> ctypes.Array:
    return (ctypes.c_double * max(1, len(values)))(*values)


def _wholes(values: Sequence[int]) -> ctypes.Array:
    return (ctypes.c_int32 * max(1, len(values)))(*values)


def route(xs: Sequence[float], ys: Sequence[float], grown: Sequence[Sequence[float]], connectors: Sequence[Sequence[int]], ends: Sequence[Sequence[float]],
          order: Sequence[int], bend: float, crossing: float) -> Optional[list[Optional[list[tuple[float, float]]]]]:
    """The routes of the connectors over the grid (``planner.route_connectors``). A connector is (column, row, heading) of its first stub and of its last;
    ``ends`` holds the two points where it meets its boxes."""
    native = library()
    if native is None:
        return None
    length = ctypes.c_int64()
    found = native.studio_route(len(xs), _numbers(xs), len(ys), _numbers(ys), len(grown), _numbers([v for g in grown for v in g]), len(connectors),
                                _wholes([v for c in connectors for v in c]), _numbers([v for e in ends for v in e]), _wholes(order), bend, crossing, ctypes.byref(length))
    if not found:
        return None
    try:
        values = found[:length.value]
    finally:
        native.studio_release(found)
    out: list[Optional[list[tuple[float, float]]]] = []
    at, width = 0, len(xs)
    for _ in connectors:
        count = values[at]
        out.append([(xs[n % width], ys[n // width]) for n in values[at + 1:at + 1 + count]] or None)
        at += 1 + count
    return out


class Drawn:
    """The lines drawn so far, and how often another line crosses them (``planner._Drawn``). One thread uses it at a time."""

    def __init__(self, native: ctypes.CDLL) -> None:
        self.native, self.held = native, native.studio_drawn_new()
        if not self.held:
            raise MemoryError
        weakref.finalize(self, native.studio_drawn_release, self.held)

    def set(self, number: int, line: Sequence[tuple[float, float]]) -> None:
        if not self.native.studio_drawn_set(self.held, number, _numbers([v for p in line for v in p]), len(line)):
            raise MemoryError

    def crossings(self, line: Sequence[tuple[float, float]], without: Sequence[int]) -> int:
        return self.native.studio_drawn_crossings(self.held, _numbers([v for p in line for v in p]), len(line), _wholes(without), len(without))
