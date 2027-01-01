"""Reading notation files written before the notation was renamed (2026-12-31).

ScratchBird Notation (``.sbnd``, ``.sbna``, ``.sbnn``) is the renamed Diagram-Design-Notation. The rename changed names only: the
language version a file states, the general profile of a view, and the endings of the files it refers to. Everything Studio writes uses
the new names. What was saved or exported earlier keeps working because every reader converts it here first; text that is already in
the new form is returned unchanged. ``static/js/cdeadmin_ui/integrations/ddn/format.js`` is the same conversion for the browser, and
both are tested against ``web/regression/javascript/cdeadmin/fixtures/notation_rename.json``.

Only statements are converted. Titles, notes and data that happen to contain an old name are the author's words and stay as written.
"""
import re

VERSION = 'sbnd_v1.00'
PROFILE = 'sbn@1'
SUFFIX = '.sbnd'
SUFFIXES = ('.sbnd', '.ddn')        # accepted when a file is opened; only the first is written

_ENDINGS = {'.ddn': '.sbnd', '.ddna': '.sbna', '.ddnn': '.sbnn'}
_VERSIONS = {'ddn-next-1': 'sbnd_v1.00', 'ddna-next-1': 'sbna_v1.00', 'ddnn-next-1': 'sbnn_v1.00'}
_NAME = re.compile(r'\.ddn[an]?$')
_VERSION_LINE = re.compile(r'^(version[ \t]+"?)(ddn[an]?-next-1)(?="?[ \t]*\r?$)', re.M)
_STRING = r'"(?:[^"\\\r\n]|\\.)*"'
# The name of a view or work area is a quoted string or one word, so a title that merely contains the old profile is never reached.
_PROFILE_LINE = re.compile(r'^([ \t]*(?:view|workarea)[ \t]+(?:' + _STRING + r'|[^\s"]+)[ \t]+as[ \t]+"?)ddn(@1)?(?=["\s]|$)', re.M)
_PROFILE_PROPERTY = re.compile(r'^([ \t]*profile[ \t]+"?)ddn@1(?="?[ \t]*\r?$)', re.M)
_FILE_STATEMENT = re.compile(r'^([ \t]*(?:diagram|include|animation|notes)[ \t]+"(?:[^"\\\r\n]|\\.)*?)(\.ddn[an]?)(?="[ \t]*\r?$)', re.M)
# ``use "shared.ddn"::Customer``; the statement word keeps quoted prose that contains ``::`` out of it.
_QUALIFIED_LINE = re.compile(r'^[ \t]*(?:use|connect|endpoint|bind|relation|view|to|from)\b.*$', re.M)
_QUALIFIED = re.compile(r'(' + _STRING + r')|([^"]+)')


def file_name(name):
    """A file name with the ending the notation uses now."""
    return _NAME.sub(lambda m: _ENDINGS[m[0]], name) if isinstance(name, str) else name


def _qualified(match):
    line = match[0]
    out, parts = [], list(_QUALIFIED.finditer(line))
    for part, following in zip(parts, [*parts[1:], None]):
        text = part[0]
        if part[1] and following is not None and following[0].startswith('::'):
            text = '"' + file_name(text[1:-1]) + '"'
        out.append(text)
    return ''.join(out) if ''.join(p[0] for p in parts) == line else line


def upgrade(text):
    """Notation text with the names in use now; the same text when it already has them."""
    if not isinstance(text, str) or 'ddn' not in text:
        return text
    text = _VERSION_LINE.sub(lambda m: m[1] + _VERSIONS[m[2]], text)
    text = _PROFILE_LINE.sub(lambda m: m[1] + 'sbn' + (m[2] or ''), text)
    text = _PROFILE_PROPERTY.sub(lambda m: m[1] + PROFILE, text)
    text = _FILE_STATEMENT.sub(lambda m: m[1] + _ENDINGS[m[2]], text)
    return _QUALIFIED_LINE.sub(_qualified, text)


def upgrade_files(files):
    """The same for a mapping of file names to text."""
    if not isinstance(files, dict):
        return files
    result = {}
    for name, text in files.items():
        renamed = file_name(name)
        if renamed in result or (renamed != name and renamed in files):
            raise ValueError(f'The files {name} and {renamed} would have the same name')
        result[renamed] = upgrade(text)
    return result


def upgrade_workspace(snapshot):
    """The same for a source workspace (``files`` and ``entry``). Anything else is returned as it is, for its reader to refuse."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('files'), dict):
        return snapshot
    result = {**snapshot, 'files': upgrade_files(snapshot['files'])}
    if 'entry' in result:
        result['entry'] = file_name(result['entry'])
    return result


def upgrade_asset(content):
    """A stored workspace asset: the workspace itself and the baseline of a native design kept beside it."""
    content = upgrade_workspace(content)
    if not isinstance(content, dict):
        return content
    return {key: {**value, 'baseline': upgrade_workspace(value['baseline'])}
            if key.endswith('Design') and isinstance(value, dict) and 'baseline' in value else value
            for key, value in content.items()}
