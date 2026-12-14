##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The version-support table lives in ``pgadmin.cdeadmin.sdk.version_policy`` (the common SDK reads it, and common code may not
import providers). This name stays for the providers and tests that import it: it is the same module object."""

import sys

from pgadmin.cdeadmin.sdk import version_policy as _module

sys.modules[__name__] = _module
