##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The engine from the command line, until its screens exist.

``flask cde-health-import PATH``  read a Nagios main configuration and keep it in ``health.fdb``
``flask cde-health-run``          run the checks (needs CDEADMIN_HEALTH_COMMANDS_ENABLED and plugin folders)
``flask cde-health-status``       the current states
``flask cde-health-export DIR``   write the configuration back as Nagios files
"""

from __future__ import annotations

import os
import time

from . import export, model, nagios_parse, nagios_resolve
from .engine import Engine
from .runner import PluginRunner
from .store import HealthStore


def read_configuration(main_path, store, imported_by, now):
    """Import: ``(findings, counts)``. Definitions with problems are listed, and what can be read is kept (HR-D, decision 11).

    With ``store=None`` this is a preview: the same reading and report, nothing kept.
    """
    main_path = os.path.abspath(main_path)

    def read_text(path):
        with open(path, encoding='utf-8', errors='replace') as handle:
            return handle.read(16 * 1024 * 1024)

    def list_folder(path):
        return [(entry.path, entry.is_dir(follow_symlinks=False)) for entry in os.scandir(path)]

    loaded = nagios_parse.load_configuration(main_path, read_text, list_folder)
    resolved = nagios_resolve.resolve(loaded.definitions)
    config = model.build(resolved, _options(loaded.main))
    options = [(name, value) for name, value, _line in (loaded.main.options if loaded.main else [])]
    if loaded.definitions and store is not None:
        store.replace_configuration(loaded.definitions, options, imported_by, now)
    findings = loaded.findings + resolved.findings + config.findings
    return findings, {'definitions': len(loaded.definitions), 'checks': len(config.checks), 'files': len(loaded.files_read)}


def _options(main):
    return {name: value for name, value, _line in (main.options if main else [])}


def configuration(store):
    definitions, main = store.configuration()
    config = model.build(nagios_resolve.resolve(definitions), _options(main))
    # The run log says who brought each command in, as well as where it is written (HR-D9).
    who = store.imported_by()
    config.commands = {name: (line, '%s, imported by %s' % (place, who)) for name, (line, place) in config.commands.items()}
    return config


def resources(path):
    """``$USERn$`` values from a Nagios resource file. Read when the engine starts and never stored."""
    found = {}
    if not path:
        return found
    with open(path, encoding='utf-8', errors='replace') as handle:
        for line in handle.read(1024 * 1024).splitlines():
            name, equals, value = line.strip().partition('=')
            if equals and name.startswith('$USER') and name.endswith('$'):
                found[name[1:-1]] = value.strip()
    return found


def init_app(app) -> None:
    import click
    from . import routes
    routes.init_app(app)

    @app.cli.command('cde-health-import')
    @click.argument('main_config', type=click.Path(exists=True, dir_okay=False))
    def health_import(main_config):
        """Read a Nagios main configuration and its object files."""
        store = HealthStore()
        try:
            findings, counts = read_configuration(main_config, store, os.environ.get('USER') or 'command line', time.time())
        finally:
            store.close()
        for finding in findings:
            click.echo('%s: %s' % (finding.severity, finding))
        click.echo('%(definitions)d definitions from %(files)d files, %(checks)d checks' % counts)

    @app.cli.command('cde-health-run')
    @click.option('--resource-file', type=click.Path(exists=True, dir_okay=False), help='$USERn$ values; read, never stored.')
    @click.option('--seconds', default=0, type=int, help='Stop after this long (0: run until stopped).')
    def health_run(resource_file, seconds):
        """Run the checks."""
        store = HealthStore()
        runner = PluginRunner(enabled=app.config.get('CDEADMIN_HEALTH_COMMANDS_ENABLED') is True,
                              folders=app.config.get('CDEADMIN_HEALTH_PLUGIN_FOLDERS') or ())
        if not runner.enabled:
            click.echo('Command execution is off (CDEADMIN_HEALTH_COMMANDS_ENABLED): nothing will be run.')
        config = configuration(store)
        from .delivery import TrayDelivery
        from pgadmin.cdeadmin.user_dashboard.routes import _feed
        engine = Engine(config, store, runner, resources=resources(resource_file), workers=app.config.get('CDEADMIN_HEALTH_WORKERS', 16),
                        delivery=TrayDelivery(_feed(app), config))
        click.echo('%d checks' % len(engine.config.checks))
        started = pruned = time.time()
        try:
            while not seconds or time.time() - started < seconds:
                engine.tick()
                if time.time() - pruned > 3600:
                    pruned = time.time()
                    store.prune(pruned, app.config.get('CDEADMIN_HEALTH_RETENTION_DAYS'))
                time.sleep(0.5)
            engine.drain()
        except KeyboardInterrupt:
            pass
        finally:
            engine.close()
            store.close()

    @app.cli.command('cde-health-status')
    def health_status():
        """The current states."""
        store = HealthStore()
        try:
            config, saved = configuration(store), store.states()
        finally:
            store.close()
        for key in sorted(config.checks):
            state = saved.get(key)
            if state is None or state.state is None:
                click.echo('%s\tnot yet checked\t%s' % (key, state.note if state else ''))
            else:
                click.echo('%s\t%s (%s %d)%s\t%s' % (key, state.state, state.state_type, state.attempt,
                                                     ' FLAPPING' if state.flapping else '', state.output))

    @app.cli.command('cde-health-export')
    @click.argument('folder', type=click.Path(file_okay=False))
    def health_export(folder):
        """Write the imported configuration as Nagios files into an empty folder."""
        store = HealthStore()
        try:
            definitions, main = store.configuration()
        finally:
            store.close()
        os.makedirs(folder, exist_ok=True)
        if os.listdir(folder):
            raise click.ClickException('The folder is not empty.')
        for name, text in export.export_files(definitions, main).items():
            with open(os.path.join(folder, name), 'w', encoding='utf-8') as handle:
                handle.write(text)
            click.echo(name)
