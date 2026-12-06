##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Data Developer services that belong to no engine (docs/DATA_DEVELOPER.md).

``masking`` is the masking engine of a masked copy (DD-TD-03 to DD-TD-05): the rules, deterministic masking, name-based rule
suggestions and the verification report. It moves no data: the copy executor and the screen are separate work.
"""
