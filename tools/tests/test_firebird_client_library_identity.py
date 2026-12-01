"""A client library the driver loaded by bare name is the same file as the configured one."""
import os
import sys

import pytest

from pgadmin.cdeadmin.providers.firebird.provider import _loaded_library_path


def test_a_name_with_a_directory_resolves_to_its_real_file(tmp_path):
    target = tmp_path / 'libreal.so.1'
    target.write_bytes(b'')
    link = tmp_path / 'liblink.so'
    link.symlink_to(target)
    assert _loaded_library_path(str(link)) == str(target.resolve())


@pytest.mark.skipif(not sys.platform.startswith('linux'), reason='uses /proc/self/maps')
def test_a_bare_name_is_found_among_the_mapped_files_not_the_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with open('/proc/self/maps', encoding='utf-8') as maps:
        mapped = next(line.split(None, 5)[5].strip() for line in maps if 'libc.so' in line or 'libc-' in line)
    name = os.path.basename(mapped)
    assert _loaded_library_path(name) == os.path.realpath(mapped)
    assert not _loaded_library_path(name).startswith(str(tmp_path))
