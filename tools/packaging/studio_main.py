##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""The start of the stand-alone program.

``studio`` starts Studio for one person on this computer and opens it in the browser. Studio starts its helpers as ``sys.executable script.py ...``, and in the
stand-alone program ``sys.executable`` is this file, so it also runs a script or ``-c`` text the way Python does."""

import multiprocessing
import os
import sys

FLAGS = {'-I', '-B', '-s', '-S', '-E', '-u', '-P'}      # what Studio's helpers are started with; the program always works this way


def as_python(arguments):
    """Run ``[flags] script.py ...`` or ``[flags] -c text ...``. False when the arguments are not of that form."""
    rest = list(arguments)
    while rest and rest[0] in FLAGS:
        rest.pop(0)
    if rest and rest[0] == '-c' and len(rest) > 1:
        sys.argv = ['-c'] + rest[2:]
        exec(compile(rest[1], '<string>', 'exec'), {'__name__': '__main__', '__builtins__': __builtins__})
        return True
    if rest and rest[0].endswith('.py') and os.path.isfile(rest[0]):
        import runpy
        sys.argv = rest
        if '-I' not in arguments:
            sys.path.insert(0, os.path.dirname(os.path.abspath(rest[0])))
        runpy.run_path(rest[0], run_name='__main__')
        return True
    return False


def prepare(data):
    """Everything that has to be known before Studio's settings are read."""
    inside = sys._MEIPASS
    os.makedirs(data, mode=0o700, exist_ok=True)
    locks = os.path.join(data, 'firebird-lock')
    os.makedirs(locks, mode=0o700, exist_ok=True)
    firebird = os.path.join(inside, 'firebird')
    os.environ.update({'SBSTUDIO_DATA_DIR': data, 'CONFIG_DISTRO_FILE_PATH': os.path.join(inside, 'studio_settings.py'), 'FIREBIRD': firebird, 'FIREBIRD_LOCK': locks,
                       'CDEADMIN_FIREBIRD_CLIENT_LIBRARY': os.path.join(firebird, 'lib', 'libfbclient.so.5.0.4')})


def start():
    import argparse
    import secrets
    import socket
    parser = argparse.ArgumentParser(prog='studio', description='Start ScratchBird Studio on this computer.')
    parser.add_argument('--port', type=int, default=0, help='the port to use on this computer (default: any free one)')
    parser.add_argument('--data', default=os.path.join(os.path.expanduser('~'), '.cdeadmin'), help='the folder for your settings and designs (default: %(default)s)')
    parser.add_argument('--no-browser', action='store_true', help='print the address and do not open a browser')
    options = parser.parse_args()
    prepare(os.path.abspath(options.data))
    desktop = 'PGADMIN_INT_PORT' in os.environ      # the desktop window chose the port and the key
    if not desktop:
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', options.port))
            os.environ['PGADMIN_INT_PORT'] = str(probe.getsockname()[1])
        os.environ['PGADMIN_INT_KEY'] = secrets.token_urlsafe(24)       # nobody else on this computer can use the address without it
    os.environ['PGADMIN_SERVER_MODE'] = 'OFF'
    import pgAdmin4
    if not desktop:
        address = 'http://127.0.0.1:%s/?key=%s' % (os.environ['PGADMIN_INT_PORT'], os.environ['PGADMIN_INT_KEY'])
        print('ScratchBird Studio is running. Press Ctrl+C to stop it.\n%s' % address, flush=True)
        if not options.no_browser:
            import threading
            import webbrowser
            threading.Timer(1, webbrowser.open, [address]).start()
    pgAdmin4.main()


if __name__ == '__main__':
    multiprocessing.freeze_support()
    if 'PGADMIN_INT_PORT' in os.environ and len(sys.argv) > 1 and os.path.basename(sys.argv[-1]) == 'CDEadmin.py':
        sys.argv = sys.argv[:1]     # started by the desktop window as ``python -s CDEadmin.py``
    if not as_python(sys.argv[1:]):
        start()
