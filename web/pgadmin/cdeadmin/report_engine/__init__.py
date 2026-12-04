##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The report engine's document model and writers (foundation F5).

``document`` defines the resolved report the writers read; ``markdown`` and
``html`` turn it into text. DOCX, ODT and PDF layout writers come later.
"""

from .document import (  # noqa: F401
    ChartUnavailable, Document, DocumentError, Gap, Heading, Image, Meta,
    PageBreak, Paragraph, Prompt, Run, SignOff, SignOffEntry, Table,
    TableOfContents,
)
from .html import write_html  # noqa: F401
from .markdown import RenderResult, write_markdown  # noqa: F401
