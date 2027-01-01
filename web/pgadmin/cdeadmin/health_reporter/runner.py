##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Run one check plugin under HR-D9.

* Off unless an administrator turned it on.
* No shell, ever. The command line is split into arguments first and macro values are put into the arguments afterwards, so a value can
  never start a second command or add an argument. (``$ARGn$`` standing alone is split, because Nagios configurations pass several options
  in one; those come from whoever wrote the configuration.)
* Only a program whose real path is inside a configured plugin folder runs, as the Studio user, with a bare environment.
* A time limit that ends the whole process group, and a limit on how much output is kept.
"""

from __future__ import annotations

import os
import re
import shlex
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Mapping, Sequence

EXIT_STATES = {0: 'OK', 1: 'WARNING', 2: 'CRITICAL', 3: 'UNKNOWN'}
OUTPUT_LIMIT = 8192
MACRO = re.compile(r'\$([A-Za-z0-9_]*)\$')
SHELL_ONLY = {'|', '||', '&&', ';', '&', '<', '>', '>>', '2>', '2>&1'}
ENVIRONMENT = ('PATH', 'LANG', 'LC_ALL', 'SYSTEMROOT', 'TZ')


class Refused(Exception):
    """The command was not run; the text says why and holds no macro values."""


@dataclass
class Outcome:
    state: str
    output: str
    long_output: str = ''
    perf: list = field(default_factory=list)
    exit_code: int | None = None
    duration: float = 0.0
    argv: tuple = ()               # resource values masked: safe to log
    ran: bool = False


def expand(token: str, macros: Mapping[str, str]) -> str:
    def value(match):
        name = match.group(1)
        if not name:
            return '$'
        if name not in macros:
            if re.fullmatch(r'ARG\d+', name):
                return ''
            raise Refused('The macro $%s$ is not available.' % name)
        return str(macros[name])
    return MACRO.sub(value, token)


def arguments(command_line: str, macros: Mapping[str, str]) -> list[str]:
    try:
        tokens = shlex.split(command_line)
    except ValueError:
        raise Refused('The command line has an unmatched quote.') from None
    if not tokens:
        raise Refused('The command line is empty.')
    if any(token in SHELL_ONLY or token.startswith(('>', '2>')) for token in tokens):
        raise Refused('The command line uses shell features (pipes or redirection). Checks run without a shell.')
    # An argument value may itself hold macros (check_x!-H $HOSTADDRESS$). They are expanded after the argument is split, so that a
    # macro value still cannot add an argument.
    plain = {name: value for name, value in macros.items() if not re.fullmatch(r'ARG\d+', name)}
    found = []
    for token in tokens:
        alone = re.fullmatch(r'\$(ARG\d+)\$', token)
        if alone:
            try:
                pieces = shlex.split(str(macros.get(alone.group(1), '')))
            except ValueError:
                raise Refused('A check argument has an unmatched quote.') from None
            found.extend(expand(piece, plain) for piece in pieces)
        else:
            inner = {name: expand(str(value), plain) for name, value in macros.items() if name not in plain and '$%s$' % name in token}
            found.append(expand(token, {**macros, **inner}))
    if any('\x00' in item for item in found):
        raise Refused('An argument holds a null character.')
    return found


def parse_perfdata(text: str) -> list[dict]:
    """``label=value[unit];warn;crit;min;max`` entries; an entry that does not parse is left out."""
    found = []
    for match in re.finditer(r"(?:'((?:[^']|'')+)'|([^\s='|]+))=(\S+)", text or ''):
        label = (match.group(1) or '').replace("''", "'") or match.group(2)
        parts = match.group(3).split(';')
        number = re.fullmatch(r'(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)([A-Za-z%]*)', parts[0])
        if not number:
            continue
        entry = {'label': label[:200], 'value': float(number.group(1)), 'unit': number.group(2)}
        for name, raw in zip(('warn', 'crit', 'min', 'max'), parts[1:5]):
            if raw:
                entry[name] = raw[:80]
        found.append(entry)
    return found[:100]


def parse_output(text: str):
    """``(first line, further lines, perfdata)`` as the plugin interface lays them out."""
    lines = text.replace('\r\n', '\n').rstrip('\n').split('\n')
    first, _, perf = lines[0].partition('|')
    long_lines, perf_lines, in_perf = [], [perf], False
    for line in lines[1:]:
        if in_perf:
            perf_lines.append(line)
        elif '|' in line:
            before, _, after = line.partition('|')
            long_lines.append(before)
            perf_lines.append(after)
            in_perf = True
        else:
            long_lines.append(line)
    return first.strip(), '\n'.join(long_lines).strip(), parse_perfdata(' '.join(perf_lines))


class PluginRunner:
    def __init__(self, *, enabled: bool = False, folders: Sequence[str] = (), timeout_state: str = 'CRITICAL'):
        self.enabled = enabled is True
        self.folders = tuple(os.path.realpath(folder) for folder in folders if folder and os.path.isabs(folder))
        self.timeout_state = timeout_state

    def program(self, path: str) -> str:
        if not os.path.isabs(path):
            raise Refused('The command must name its program with a full path (usually through $USER1$).')
        real = os.path.realpath(path)
        if not any(real.startswith(folder.rstrip(os.sep) + os.sep) for folder in self.folders):
            raise Refused('The program is not inside a configured plugin folder.')
        if not os.path.isfile(real) or not os.access(real, os.X_OK):
            raise Refused('The program does not exist or is not executable.')
        return real

    def run(self, command_line: str, macros: Mapping[str, str], *, timeout: float = 60.0, secrets: Sequence[str] = ()) -> Outcome:
        """``secrets`` are resource-macro values: masked in the logged arguments and in the output."""
        hidden = sorted((value for value in secrets if value and len(value) > 2), key=len, reverse=True)

        def mask(text):
            for value in hidden:
                text = text.replace(value, '***')
            return text
        if not self.enabled:
            return Outcome('UNKNOWN', 'Not run: command execution is off.')
        try:
            argv = arguments(command_line, macros)
            program = self.program(argv[0])
        except Refused as refusal:
            return Outcome('UNKNOWN', 'Not run: %s' % mask(str(refusal)))
        logged = tuple([program] + [mask(item) for item in argv[1:]])
        started = time.monotonic()
        try:
            process = subprocess.Popen([program] + argv[1:], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       env={key: os.environ[key] for key in ENVIRONMENT if key in os.environ},
                                       cwd=os.path.dirname(program), start_new_session=os.name != 'nt', close_fds=True)
        except OSError:
            return Outcome('UNKNOWN', 'Not run: the system could not start the program.', argv=logged)
        kept = bytearray()

        def read():
            while True:
                chunk = process.stdout.read1(4096)
                if not chunk:
                    return
                if len(kept) < OUTPUT_LIMIT:
                    kept.extend(chunk[:OUTPUT_LIMIT - len(kept)])

        def end_group():
            try:
                if os.name != 'nt':
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            except (ProcessLookupError, PermissionError, OSError):
                pass
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        timed_out = False
        try:
            process.wait(timeout=max(0.1, timeout))
        except subprocess.TimeoutExpired:
            timed_out = True
            end_group()
            process.wait()
        reader.join(1.0)
        if reader.is_alive():                              # something it started still holds the pipe
            end_group()
            reader.join(1.0)
        else:
            process.stdout.close()
        duration = time.monotonic() - started
        if timed_out:
            return Outcome(self.timeout_state, '(Check timed out after %g seconds)' % timeout, exit_code=None, duration=duration,
                           argv=logged, ran=True)
        first, long_output, perf = parse_output(mask(bytes(kept).decode('utf-8', 'replace')))
        state = EXIT_STATES.get(process.returncode)
        if state is None:
            state, first = 'UNKNOWN', '(Plugin ended with exit code %s) %s' % (process.returncode, first)
        return Outcome(state, first or '(No output from the plugin)', long_output, perf, process.returncode, duration, logged, True)
