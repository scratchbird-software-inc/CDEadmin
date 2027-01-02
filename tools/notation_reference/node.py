"""Starts the notation project's own tools, which Studio is compared with in tests. Studio itself does not use Node, and the installer holds none of this.

The five programs beside this file were Studio's until 2 January 2027. ``web/pgadmin/cdeadmin/workspace/sbn_reader.py`` and ``sbn_facts.py`` do their work now.
They stay as the other side of the comparison (``tools/tests/test_sbn_reader_reference.py``). They load the copy of the notation project's library in
``web/pgadmin/static/vendor/ddn``, which is under the GPL, so nothing under ``web`` may load them.
"""
import os
import subprocess
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADMISSION = HERE / 'workspace_admission.mjs'
NODE_HEAP_OPTION = '--max-old-space-size=384'
# SBN runners get only these variables: no HOME, credentials or proxies.
RUNNER_ENVIRONMENT = ('PATH', 'SYSTEMROOT', 'TMPDIR')
_NODE_PATHS = {}
_NODE_LOCK = threading.Lock()


def runner_environment():
    """The minimal environment every SBN runner process receives."""
    return {key: os.environ[key] for key in RUNNER_ENVIRONMENT
            if key in os.environ}


def node_executable(node='node'):
    """The Node binary behind ``node``, as an absolute path.

    A version-manager shim (asdf, nvm and the like) is a script that needs
    HOME and its own variables, which the minimal runner environment does
    not carry: it fails before Node starts ("$HOME is not defined"). So
    Node is asked once, with the inherited environment, for its own
    executable, and runners start that binary directly. When the answer
    is not an executable file, ``node`` is returned unchanged and the
    runner reports its own failure.
    """
    with _NODE_LOCK:
        if node not in _NODE_PATHS:
            try:
                result = subprocess.run(
                    [node, '-p', 'process.execPath'], capture_output=True,
                    text=True, timeout=15, check=False)
                path = result.stdout.strip()
                ok = (result.returncode == 0 and os.path.isabs(path) and
                      os.path.isfile(path) and os.access(path, os.X_OK))
            except (OSError, subprocess.TimeoutExpired):
                ok, path = False, ''
            if not ok:
                return node
            _NODE_PATHS[node] = path
        return _NODE_PATHS[node]
