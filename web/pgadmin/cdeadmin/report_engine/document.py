##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The resolved report a writer reads (docs/REPORTING.md, RP-TPL-01, RP-D9).

A *resolved* document is what is left after a template has been filled: every
field has its value, every source has been read, and the person's edits are
in the text. It is plain data, so a writer is a pure function of the document
and its options and never reads a database, a clock or a file. The text a
writer produces is therefore the same every time for the same document.

What the editor knows and a writer does not need (which part is generated and
which is edited) is not carried here: the sent document is clean. What a
reader must still see is kept as visible content: a source the person could
not see is a ``Gap`` that says so (RP-D20), and a prompted field nobody filled
in is a ``Prompt`` that shows its guidance.
"""

from dataclasses import dataclass, field
from typing import Optional, Tuple, Union


class DocumentError(ValueError):
    """The document is malformed; a writer refuses it instead of guessing."""


IMAGE_TYPES = {
    'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif',
    'image/webp': 'webp',
}
SIGN_OFF_STATES = ('approved', 'changes_requested', 'pending')
MAX_HEADING_LEVEL = 4
MAX_IMAGE_BYTES = 10 * 1024 * 1024


def _text(value, name, allow_empty=True):
    if not isinstance(value, str):
        raise DocumentError('%s must be text' % name)
    if not allow_empty and not value.strip():
        raise DocumentError('%s cannot be empty' % name)
    return value


@dataclass(frozen=True)
class Run:
    """A piece of text with its formatting; ``link`` is an address."""
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    link: Optional[str] = None

    def __post_init__(self):
        _text(self.text, 'A run of text')


def _runs(value):
    if isinstance(value, str):
        return (Run(value),)
    runs = tuple(value)
    if not all(isinstance(r, Run) for r in runs):
        raise DocumentError('A paragraph is text or a sequence of runs')
    return runs


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    sensitive: bool = False

    def __post_init__(self):
        if not isinstance(self.level, int) or not (
                1 <= self.level <= MAX_HEADING_LEVEL):
            raise DocumentError(
                'A heading level is 1 to %d' % MAX_HEADING_LEVEL)
        _text(self.text, 'A heading', allow_empty=False)


@dataclass(frozen=True)
class Paragraph:
    runs: Tuple[Run, ...]
    sensitive: bool = False

    def __init__(self, runs, sensitive=False):
        object.__setattr__(self, 'runs', _runs(runs))
        object.__setattr__(self, 'sensitive', bool(sensitive))


@dataclass(frozen=True)
class Gap:
    """A source the person cannot see: shown as a gap, never hidden (RP-D20)."""
    text: str = 'No access to this data'

    def __post_init__(self):
        _text(self.text, 'A gap', allow_empty=False)


@dataclass(frozen=True)
class Prompt:
    """A field a person must write; unfilled it shows its guidance."""
    guidance: str
    text: Optional[str] = None
    sensitive: bool = False

    def __post_init__(self):
        _text(self.guidance, 'Guidance')
        if self.text is not None:
            _text(self.text, 'A prompted answer')

    @property
    def filled(self):
        return self.text is not None and bool(self.text.strip())


@dataclass(frozen=True)
class Table:
    columns: Tuple[str, ...]
    rows: Tuple[Tuple[str, ...], ...]
    caption: Optional[str] = None
    right_align: Tuple[int, ...] = ()
    sensitive: bool = False

    def __init__(self, columns, rows, caption=None, right_align=(),
                 sensitive=False):
        columns = tuple(_text(c, 'A column name') for c in columns)
        if not columns:
            raise DocumentError('A table has at least one column')
        built = []
        for row in rows:
            cells = tuple(_text(c, 'A table cell') for c in row)
            if len(cells) != len(columns):
                raise DocumentError(
                    'Every row has %d cells like the header' % len(columns))
            built.append(cells)
        for index in right_align:
            if not isinstance(index, int) or not 0 <= index < len(columns):
                raise DocumentError('A right-aligned column is a column')
        object.__setattr__(self, 'columns', columns)
        object.__setattr__(self, 'rows', tuple(built))
        object.__setattr__(self, 'caption', caption)
        object.__setattr__(self, 'right_align', tuple(right_align))
        object.__setattr__(self, 'sensitive', bool(sensitive))


@dataclass(frozen=True)
class Image:
    """A picture or a chart drawn as a picture; the alternative text is
    required (RP-D26)."""
    data: bytes
    media_type: str
    alt: str
    caption: Optional[str] = None
    sensitive: bool = False

    def __post_init__(self):
        if self.media_type not in IMAGE_TYPES:
            raise DocumentError(
                'An image is one of: %s' % ', '.join(sorted(IMAGE_TYPES)))
        if not isinstance(self.data, (bytes, bytearray)) or not self.data:
            raise DocumentError('An image has data')
        if len(self.data) > MAX_IMAGE_BYTES:
            raise DocumentError('An image is at most 10 MB')
        _text(self.alt, 'Alternative text', allow_empty=False)


@dataclass(frozen=True)
class ChartUnavailable:
    """A chart that could not be drawn: a framed note with its reason and
    its alternative text (RP-D26)."""
    reason: str
    alt: str

    def __post_init__(self):
        _text(self.reason, 'A reason', allow_empty=False)
        _text(self.alt, 'Alternative text', allow_empty=False)


@dataclass(frozen=True)
class PageBreak:
    pass


@dataclass(frozen=True)
class TableOfContents:
    max_level: int = 3

    def __post_init__(self):
        if not isinstance(self.max_level, int) or not (
                1 <= self.max_level <= MAX_HEADING_LEVEL):
            raise DocumentError(
                'A table of contents goes to level 1 to %d'
                % MAX_HEADING_LEVEL)


@dataclass(frozen=True)
class SignOffEntry:
    name: str
    role: str
    state: str
    at: Optional[str] = None
    version: Optional[int] = None
    note: Optional[str] = None

    def __post_init__(self):
        _text(self.name, 'An approver', allow_empty=False)
        _text(self.role, 'A role')
        if self.state not in SIGN_OFF_STATES:
            raise DocumentError(
                'A sign-off state is one of: %s' % ', '.join(SIGN_OFF_STATES))


@dataclass(frozen=True)
class SignOff:
    """Approvers in order, with person, time and exact version (RP-D11)."""
    entries: Tuple[SignOffEntry, ...]

    def __init__(self, entries):
        object.__setattr__(self, 'entries', tuple(entries))
        if not all(isinstance(e, SignOffEntry) for e in self.entries):
            raise DocumentError('A sign-off is a sequence of entries')


Block = Union[Heading, Paragraph, Gap, Prompt, Table, Image, ChartUnavailable,
              PageBreak, TableOfContents, SignOff]
_BLOCKS = (Heading, Paragraph, Gap, Prompt, Table, Image, ChartUnavailable,
           PageBreak, TableOfContents, SignOff)


@dataclass(frozen=True)
class Meta:
    """The header and footer fields (RP-TPL-02, RP-D23)."""
    title: str
    template_name: Optional[str] = None
    template_version: Optional[int] = None
    generated_at: Optional[str] = None
    as_of: Optional[str] = None
    author: Optional[str] = None
    classification: Optional[str] = None
    language: str = 'en'

    def __post_init__(self):
        _text(self.title, 'A title', allow_empty=False)


@dataclass(frozen=True)
class Document:
    meta: Meta
    blocks: Tuple[Block, ...] = field(default_factory=tuple)

    def __post_init__(self):
        blocks = tuple(self.blocks)
        for block in blocks:
            if not isinstance(block, _BLOCKS):
                raise DocumentError(
                    'Unknown block %s' % type(block).__name__)
        object.__setattr__(self, 'blocks', blocks)

    def headings(self, max_level=MAX_HEADING_LEVEL):
        return [b for b in self.blocks
                if isinstance(b, Heading) and b.level <= max_level]
