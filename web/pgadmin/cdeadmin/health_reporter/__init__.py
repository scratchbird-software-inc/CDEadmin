##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Health Reporter engine core: reading, checking, running and writing Nagios-format monitoring configuration.

Written clean-room from the public description of the configuration language
(docs/HEALTH_REPORTER.md). Section 13 phase 1: the engine runs from the command line only (``commands.py``); no screen reaches it.
"""
