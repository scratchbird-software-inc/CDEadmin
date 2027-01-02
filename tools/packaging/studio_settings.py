##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Settings of the stand-alone program: one person, on this computer. They are read as the distribution's settings (config_overrides.py)."""

import os
import sys

DATA_DIR = os.environ['SBSTUDIO_DATA_DIR']
SERVER_MODE = False
DEFAULT_SERVER = '127.0.0.1'
MASTER_PASSWORD_REQUIRED = False
UPGRADE_CHECK_ENABLED = False
ENABLE_CLOUD_DEPLOYMENT = False
USER_CONFIGURATION_DATABASE_PATH = os.path.join(DATA_DIR, 'user_configuration.fdb')
CDEADMIN_SQLITE_STARTUP_POLICY = os.path.join(DATA_DIR, 'sqlite-startup-policy.json')
for _name, _file in {'ARRAY': 'arrays', 'EXPERT': 'expert', 'INTCK': 'intck', 'PREUPDATE': 'preupdate', 'RBU': 'rbu', 'RECOVERY': 'recovery', 'SESSION': 'sessions'}.items():
    globals()['CDEADMIN_SQLITE_%s_LIBRARY' % _name] = os.path.join(sys._MEIPASS, 'sqlite', 'libcdeadmin_sqlite_%s.so' % _file)
