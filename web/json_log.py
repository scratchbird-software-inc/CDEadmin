##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Log lines as JSON, one object a line, for a program that collects logs (``JSON_LOGGER`` in config.py).

It stands outside the package ``pgadmin`` because the web server of the Docker image reads it before Studio starts (pkg/docker/gunicorn_config.py)."""

import json
import logging


class JsonFormatter(logging.Formatter):
    """``fmt`` names the keys of the line and the value of each, as attributes of a log record: ``{'time': 'asctime', 'level': 'levelname'}``."""

    def __init__(self, fmt, datefmt=None, style='%', **_other):
        super().__init__(datefmt=datefmt)
        self.keys = dict(fmt)

    def format(self, record):
        line = {}
        for key, name in self.keys.items():
            if name == 'asctime':
                line[key] = self.formatTime(record, self.datefmt)
            elif name == 'message':
                line[key] = self._message(record)
            else:
                line[key] = getattr(record, name, None)
        return json.dumps(line, default=str)

    def _message(self, record):
        """The text with the trace of an error after it, as the ordinary log shows it."""
        text = record.getMessage()
        for more in (self.formatException(record.exc_info) if record.exc_info else record.exc_text, self.formatStack(record.stack_info) if record.stack_info else None):
            if more:
                text += ('' if text.endswith('\n') else '\n') + more
        return text
