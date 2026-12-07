##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Report templates (docs/REPORTING.md RP-TPL, phases 1 and 2): the template model, its store, a preview, and the routes.

``model`` validates a template (blocks, parameters, styles, header and footer) and says where it is wrong; ``preview`` turns a template with
parameters and a data provider into the resolved document the writers in ``report_engine`` already render; ``store`` keeps templates, their
status and their approved versions in ``reports.fdb``; ``routes`` serves them to the designer. Generating a real report, the editor, sign-off
and sending are later phases and are not here.
"""
