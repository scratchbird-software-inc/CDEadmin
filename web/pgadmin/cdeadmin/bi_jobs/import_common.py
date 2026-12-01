##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Pieces shared by the importers of other BI tools' export files (Superset, Metabase): the loss report, name clean-up and safe ZIP
reading.  Imports never copy connection details from a file and never read YAML other than with ``yaml.safe_load``."""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from typing import Any

import yaml

from .errors import BIJobError

MAX_FILES = 500
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_ENTRY_BYTES = 8 * 1024 * 1024
NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_ .-]{0,119}$')
IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


class Report:
    """Collects the loss report: what was imported with changes, and what was not imported."""

    def __init__(self):
        self.items: list[dict] = []

    def add(self, kind: str, name: str, message: str, level: str = 'lost') -> None:
        self.items.append({'level': level, 'kind': kind, 'name': name, 'message': message})


def clean_name(raw: Any, fallback: str, taken: set, pattern: re.Pattern, allow_space: bool) -> str:
    text = re.sub(r'[^A-Za-z0-9_ .-]' if allow_space else r'[^A-Za-z0-9_]', '_', str(raw or '').strip()) or fallback
    if not re.match(r'[A-Za-z_]', text):
        text = '_' + text
    text = text[:100]
    name, n = text, 2
    while name.lower() in taken or not pattern.match(name):
        name, n = f'{text}_{n}', n + 1
    taken.add(name.lower())
    return name



def safe_zip(data: bytes) -> tuple[zipfile.ZipFile, dict]:
    """Open a ZIP after checking its size and paths; returns the archive and ``{clean path: info}`` for its files."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError):
        raise BIJobError('this is not a ZIP archive', path='bundle')
    infos = [i for i in archive.infolist() if not i.is_dir()]
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_TOTAL_BYTES or any(i.file_size > MAX_ENTRY_BYTES for i in infos):
        raise BIJobError('the archive is too large to import', path='bundle')
    names = {}
    for info in infos:
        clean = posixpath.normpath(info.filename.replace('\\', '/'))
        if clean.startswith('/') or clean.startswith('..') or '/../' in f'/{clean}/':
            raise BIJobError('the archive holds an unsafe path', path=info.filename)
        names[clean] = info
    return archive, names


class _SafeLoader(yaml.SafeLoader):
    """``SafeLoader`` that also reads a bare ``=`` (YAML's "value" tag, which Metabase writes for its equality operator) as that text."""


_SafeLoader.add_constructor('tag:yaml.org,2002:value', lambda loader, node: loader.construct_scalar(node))


def load_yaml(archive: zipfile.ZipFile, names: dict, path: str) -> Any:
    """One YAML document of the archive (``safe_load``; tags that build objects are refused)."""
    try:
        return yaml.load(archive.read(names[path]).decode('utf-8'), Loader=_SafeLoader)      # a SafeLoader: builds no objects
    except (yaml.YAMLError, UnicodeDecodeError):
        raise BIJobError('a file in the archive is not valid YAML', path=path)
