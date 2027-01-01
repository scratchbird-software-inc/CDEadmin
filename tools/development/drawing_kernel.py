#!/usr/bin/env python3
##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Build the native part of the diagram drawing (tools/native/drawing_kernel) into web/pgadmin/cdeadmin/ddn_render/native.

The program works without it, more slowly: the same search exists in Python. Nothing is built when the sources have not changed."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'tools/native/drawing_kernel'
TARGET = ROOT / 'web/pgadmin/cdeadmin/ddn_render/native'
STEM = 'studio_drawing_kernel'


def build(area):
    inputs = {'system': platform.system(), 'machine': platform.machine(),
              **{p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(SOURCE.iterdir()) if p.is_file()}}
    marker = TARGET / 'build.json'
    if marker.is_file():
        previous = json.loads(marker.read_text(encoding='utf8'))
        library = TARGET / previous.get('library', 'missing')
        if previous.get('inputs') == inputs and library.is_file() and hashlib.sha256(library.read_bytes()).hexdigest() == previous.get('sha256'):
            return library
    area = Path(area) / 'drawing-kernel'
    area.mkdir(parents=True, exist_ok=True)
    extra = ['-A', 'ARM64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x64'] if os.name == 'nt' else []
    subprocess.run(['cmake', '-S', str(SOURCE), '-B', str(area), '-DCMAKE_BUILD_TYPE=Release', *extra], check=True)
    subprocess.run(['cmake', '--build', str(area), '--config', 'Release'], check=True)
    built = next((p for folder in (area, area / 'Release') for p in folder.glob(STEM + '.*') if p.suffix in ('.so', '.dll', '.dylib')), None)
    if built is None:
        raise RuntimeError('The build of the drawing kernel did not produce a library')
    TARGET.mkdir(parents=True, exist_ok=True)
    library = TARGET / built.name
    staged = library.with_suffix('.new')                      # replaced in one step, so a running program keeps the file it has open
    shutil.copy2(built, staged)
    os.replace(staged, library)
    marker.write_text(json.dumps({'inputs': inputs, 'library': library.name, 'sha256': hashlib.sha256(library.read_bytes()).hexdigest()}, indent=2) + '\n', encoding='utf8')
    return library


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: drawing_kernel.py <folder for the build files>')
    print(build(sys.argv[1]))
