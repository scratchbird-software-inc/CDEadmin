##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Errors of the BI job layer."""


class BIJobError(ValueError):
    """A job, datasource or cache setting is invalid."""

    def __init__(self, message, *, path=''):
        super().__init__(f'{path}: {message}' if path else message)
        self.path = path
