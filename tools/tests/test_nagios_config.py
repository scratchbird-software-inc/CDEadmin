"""Reading and checking Nagios-format configuration (HR-NAG-CFG, item 10)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.health_reporter.nagios_parse import (  # noqa: E402
    load_configuration, parse_main_config, parse_objects, split_command_call,
)
from pgadmin.cdeadmin.health_reporter.nagios_resolve import resolve  # noqa: E402

SAMPLE = """
# A small estate, written for this test.
define timeperiod {
    timeperiod_name  24x7
    alias            All the time
    monday           00:00-24:00
}
define command {
    command_name     check_ping
    command_line     $USER1$/check_ping -H $HOSTADDRESS$ -w $ARG1$ -c $ARG2$
}
define command {
    command_name     notify-by-email
    command_line     /bin/true            ; not a real command
}
define contact {
    contact_name     dba
    host_notification_period      24x7
    service_notification_period   24x7
    host_notification_commands    notify-by-email
    service_notification_commands notify-by-email
    email            dba@example.com
}
define contactgroup {
    contactgroup_name  dbas
    members            dba
}
define host {
    name                 linux-server
    register             0
    check_command        check_ping!100,20%!500,60%
    check_period         24x7
    notification_period  24x7
    contact_groups       dbas
    max_check_attempts   3
}
define host {
    use         linux-server
    host_name   db-host-3
    address     10.20.12.33
    hostgroups  database-hosts
    _RACK       R12
}
define hostgroup {
    hostgroup_name  database-hosts
    members         db-host-3
}
define service {
    name                  generic-service
    register              0
    check_period          24x7
    notification_period   24x7
    contact_groups        dbas
    max_check_attempts    3
}
define service {
    use                  generic-service
    host_name            db-host-3
    service_description  Disk /data
    check_command        check_ping!10!20
}
"""


def problems(result):
    return [(f.code, f.line) for f in result.findings]


class SyntaxTests(unittest.TestCase):
    def test_a_sample_estate_reads_and_checks_clean(self):
        parsed = parse_objects(SAMPLE, 'estate.cfg')
        self.assertEqual([], parsed.findings)
        self.assertEqual(10, len(parsed.definitions))
        result = resolve(parsed.definitions)
        self.assertEqual([], result.findings)
        self.assertEqual(
            ['db-host-3'], [h.name for h in result.of_type('host')])
        self.assertEqual(['db-host-3 / Disk /data'],
                         [s.name for s in result.of_type('service')])

    def test_comments_and_escaped_semicolons(self):
        text = ('define command {\n'
                '  command_name  c   ; the name\n'
                '  command_line  echo a\\;b ; trailing\n'
                '# whole line\n'
                '; also a whole line\n'
                '}\n')
        d = parse_objects(text).definitions[0]
        self.assertEqual('c', d.attrs['command_name'])
        self.assertEqual('echo a;b', d.attrs['command_line'])

    def test_windows_line_ends_a_byte_order_mark_and_a_brace_on_the_next_line(self):
        text = '﻿define host\r\n{\r\n  host_name  h\r\n  address 1.2.3.4\r\n}\r\n'
        parsed = parse_objects(text)
        self.assertEqual([], parsed.findings)
        self.assertEqual({'host_name': 'h', 'address': '1.2.3.4'},
                         parsed.definitions[0].attrs)

    def test_values_keep_their_inner_spaces_and_lines_are_recorded(self):
        parsed = parse_objects('define service {\n service_description  Disk   /data \n}\n')
        d = parsed.definitions[0]
        self.assertEqual('Disk   /data', d.attrs['service_description'])
        self.assertEqual(2, d.lines['service_description'])
        self.assertEqual(1, d.line)

    def test_plain_language_findings_with_file_and_line(self):
        cases = (
            ('define bogus {\n}\n', 'unknown-object-type', 1),
            ('define host {\n host_name h\n', 'unclosed-definition', 1),
            ('stray words\n', 'outside-definition', 1),
            ('define host\nhost_name h\n', 'missing-brace', 1),
            ('define host {\n host_name a\n host_name b\n}\n',
             'repeated-setting', 3),
            ('define hostextinfo {\n host_name a\n}\n', 'obsolete-object', 1),
        )
        for text, code, line in cases:
            found = [(f.code, f.line) for f in parse_objects(text, 'a.cfg').findings]
            self.assertIn((code, line), found, text)
        finding = parse_objects('define bogus {\n}\n', 'a.cfg').findings[0]
        self.assertEqual('a.cfg:1: Studio does not know the object type "bogus".',
                         str(finding))

    def test_command_calls_split_on_bangs(self):
        self.assertEqual(('check_ping', ['100,20%', '500,60%']),
                         split_command_call('check_ping!100,20%!500,60%'))
        self.assertEqual(('c', []), split_command_call('c'))
        self.assertEqual(('', []), split_command_call(None))


class MainConfigTests(unittest.TestCase):
    def test_every_option_and_repeat_is_kept_in_order(self):
        main = parse_main_config(
            '# comment\ncfg_file=a.cfg\ncfg_file = b.cfg ; two\n'
            'log_file=/var/log/x.log\nnot an option\n', 'nagios.cfg')
        self.assertEqual(['a.cfg', 'b.cfg'], main.values('cfg_file'))
        self.assertEqual(['/var/log/x.log'], main.values('log_file'))
        self.assertEqual([('not-an-option', 5)],
                         [(f.code, f.line) for f in main.findings])
        self.assertEqual(['cfg_file', 'cfg_file', 'log_file'],
                         [n for n, _, _ in main.options])


class LoaderTests(unittest.TestCase):
    def source(self, files):
        def read_text(path):
            if path in files and files[path] is not None:
                return files[path]
            raise KeyError(path)

        def list_folder(path):
            prefix = path.rstrip('/') + '/'
            seen = {}
            for name in files:
                if name.startswith(prefix):
                    rest = name[len(prefix):]
                    head = rest.split('/')[0]
                    seen[prefix + head] = '/' in rest
            return [(p, is_dir) for p, is_dir in seen.items()]
        return read_text, list_folder

    def test_files_and_folders_named_by_the_main_file_are_read(self):
        files = {
            '/c/nagios.cfg': 'cfg_file=hosts.cfg\ncfg_dir=conf.d\n',
            '/c/hosts.cfg': 'define host {\n host_name a\n}\n',
            '/c/conf.d/b.cfg': 'define host {\n host_name b\n}\n',
            '/c/conf.d/deep/c.cfg': 'define host {\n host_name c\n}\n',
            '/c/conf.d/notes.txt': 'ignored',
        }
        loaded = load_configuration('/c/nagios.cfg', *self.source(files))
        self.assertEqual([], loaded.findings)
        self.assertEqual(['a', 'b', 'c'],
                         sorted(d.attrs['host_name'] for d in loaded.definitions))
        self.assertNotIn('/c/conf.d/notes.txt', loaded.files_read)

    def test_a_path_outside_the_chosen_folder_is_not_read(self):
        files = {
            '/c/nagios.cfg': 'cfg_file=../secret.cfg\ncfg_file=/etc/other.cfg\n'
                             'cfg_dir=/etc\n',
            '/secret.cfg': 'define host {\n host_name leaked\n}\n',
            '/etc/other.cfg': 'define host {\n host_name leaked2\n}\n',
        }
        loaded = load_configuration('/c/nagios.cfg', *self.source(files))
        self.assertEqual([], loaded.definitions)
        self.assertEqual(['outside-folder'] * 3,
                         [f.code for f in loaded.findings])

    def test_a_missing_file_and_a_missing_main_are_reported_not_raised(self):
        files = {'/c/nagios.cfg': 'cfg_file=gone.cfg\n'}
        loaded = load_configuration('/c/nagios.cfg', *self.source(files))
        self.assertEqual(['cannot-read'], [f.code for f in loaded.findings])
        missing = load_configuration('/c/none.cfg', *self.source(files))
        self.assertEqual(['cannot-read'], [f.code for f in missing.findings])

    def test_a_file_named_twice_is_read_once(self):
        files = {'/c/nagios.cfg': 'cfg_file=a.cfg\ncfg_file=a.cfg\n',
                 '/c/a.cfg': 'define host {\n host_name a\n}\n'}
        loaded = load_configuration('/c/nagios.cfg', *self.source(files))
        self.assertEqual(1, len(loaded.definitions))


def check(text):
    return resolve(parse_objects(text, 't.cfg').definitions)


class InheritanceTests(unittest.TestCase):
    def test_own_values_win_and_the_source_of_each_value_is_recorded(self):
        result = check(
            'define host {\n name base\n register 0\n address 1.1.1.1\n'
            ' max_check_attempts 3\n}\n'
            'define host {\n use base\n host_name h\n address 2.2.2.2\n}\n')
        h = result.get('host', 'h')
        self.assertEqual('2.2.2.2', h.attrs['address'])
        self.assertEqual('3', h.attrs['max_check_attempts'])
        self.assertEqual('own', h.sources['address'])
        self.assertEqual('base', h.sources['max_check_attempts'])
        self.assertEqual(['base'], h.templates)
        self.assertEqual([], result.findings)

    def test_name_use_and_register_are_not_inherited(self):
        result = check(
            'define host {\n name base\n register 0\n}\n'
            'define host {\n use base\n host_name h\n}\n')
        attrs = result.get('host', 'h').attrs
        self.assertNotIn('name', attrs)
        self.assertNotIn('use', attrs)
        self.assertNotIn('register', attrs)

    def test_templates_are_not_objects(self):
        result = check('define host {\n name base\n register 0\n}\n')
        self.assertEqual([], result.objects)

    def test_a_chain_of_templates(self):
        result = check(
            'define host {\n name a\n register 0\n x 1\n y 1\n}\n'
            'define host {\n name b\n use a\n register 0\n y 2\n}\n'
            'define host {\n use b\n host_name h\n}\n')
        h = result.get('host', 'h')
        self.assertEqual(('1', '2'), (h.attrs['x'], h.attrs['y']))
        self.assertEqual(('a', 'b'), (h.sources['x'], h.sources['y']))

    def test_first_listed_template_has_priority(self):
        result = check(
            'define host {\n name a\n register 0\n x from-a\n}\n'
            'define host {\n name b\n register 0\n x from-b\n z from-b\n}\n'
            'define host {\n use a,b\n host_name h\n}\n')
        h = result.get('host', 'h')
        self.assertEqual('from-a', h.attrs['x'])
        self.assertEqual('from-b', h.attrs['z'])

    def test_plus_adds_to_an_inherited_list_and_null_cancels(self):
        result = check(
            'define host {\n name base\n register 0\n hostgroups linux\n'
            ' contacts dba\n}\n'
            'define host {\n use base\n host_name h\n hostgroups +web\n'
            ' contacts null\n}\n'
            'define hostgroup {\n hostgroup_name linux\n}\n'
            'define hostgroup {\n hostgroup_name web\n}\n')
        h = result.get('host', 'h')
        self.assertEqual('linux,web', h.attrs['hostgroups'])
        self.assertEqual('own + base', h.sources['hostgroups'])
        self.assertNotIn('contacts', h.attrs)
        self.assertEqual([], result.findings)

    def test_custom_variables_inherit_like_other_values(self):
        result = check(
            'define host {\n name base\n register 0\n _SITE Toronto\n}\n'
            'define host {\n use base\n host_name h\n}\n')
        self.assertEqual('Toronto', result.get('host', 'h').attrs['_SITE'])


class CheckTests(unittest.TestCase):
    def codes(self, text):
        return [(f.code, f.line) for f in check(text).findings]

    def test_unknown_template(self):
        self.assertIn(('unknown-template', 2), self.codes(
            'define host {\n use nope\n host_name h\n}\n'))

    def test_template_loop(self):
        found = self.codes(
            'define host {\n name a\n use b\n register 0\n}\n'
            'define host {\n name b\n use a\n register 0\n}\n'
            'define host {\n use a\n host_name h\n}\n')
        self.assertIn(('template-loop', 3), found)
        check(  # and it does not hang
            'define host {\n name a\n use a\n register 0\n}\n')

    def test_a_template_needs_a_name_and_names_are_unique(self):
        self.assertIn(('template-without-name', 1), self.codes(
            'define host {\n register 0\n}\n'))
        self.assertEqual(['duplicate-template'], [c for c, _ in self.codes(
            'define host {\n name a\n register 0\n}\n'
            'define host {\n name a\n register 0\n}\n')])

    def test_missing_and_duplicate_names(self):
        self.assertIn(('missing-name', 1), self.codes('define host {\n address x\n}\n'))
        self.assertIn(('missing-name', 1), self.codes(
            'define service {\n service_description d\n}\n'))
        found = self.codes('define host {\n host_name h\n}\n'
                           'define host {\n host_name h\n}\n')
        self.assertEqual([('duplicate-object', 4)], found)

    def test_services_are_identified_by_host_and_description(self):
        result = check(
            'define host {\n host_name h\n}\n'
            'define service {\n host_name h\n service_description a\n}\n'
            'define service {\n host_name h\n service_description b\n}\n')
        self.assertEqual([], result.findings)
        self.assertEqual(2, len(result.of_type('service')))
        dup = self.codes(
            'define host {\n host_name h\n}\n'
            'define service {\n host_name h\n service_description a\n}\n'
            'define service {\n host_name h\n service_description a\n}\n')
        self.assertEqual([('duplicate-object', 8)], dup)

    def test_references_to_things_that_do_not_exist(self):
        text = ('define host {\n host_name h\n parents p\n hostgroups g\n'
                ' contacts c\n contact_groups cg\n check_command nope!1!2\n'
                ' check_period never\n}\n')
        refs = [f.message for f in check(text).findings
                if f.code == 'undefined-reference']
        self.assertEqual(6, len(refs))
        self.assertIn('The host "h" refers to the host "p", which is not '
                      'defined.', refs)
        self.assertIn('The host "h" refers to the command "nope", which is '
                      'not defined.', refs)
        self.assertIn('The host "h" refers to the time period "never", '
                      'which is not defined.', refs)

    def test_commas_inside_a_command_call_do_not_split_it(self):
        text = ('define command {\n command_name check_x\n}\n'
                'define host {\n host_name h\n check_command check_x!1,2%!3,4%\n}\n')
        self.assertEqual([], check(text).findings)

    def test_notification_commands_are_a_list(self):
        text = ('define command {\n command_name a\n}\n'
                'define command {\n command_name b\n}\n'
                'define contact {\n contact_name c\n'
                ' host_notification_commands a,b\n'
                ' service_notification_commands a,missing\n}\n')
        found = [f.message for f in check(text).findings]
        self.assertEqual(1, len(found))
        self.assertIn('"missing"', found[0])

    def test_the_line_of_a_bad_reference_is_the_line_of_the_setting(self):
        found = self.codes('define host {\n host_name h\n parents p\n}\n')
        self.assertEqual([('undefined-reference', 3)], found)

    def test_a_wildcard_is_not_a_reference_and_an_exclusion_must_exist(self):
        ok = self.codes(
            'define hostgroup {\n hostgroup_name g\n}\n'
            'define service {\n host_name *\n service_description s\n'
            ' hostgroup_name !g\n}\n')
        self.assertEqual([], ok)
        typo = self.codes(
            'define service {\n host_name *\n service_description s\n'
            ' hostgroup_name !nobody\n}\n')
        self.assertEqual([('undefined-reference', 4)], typo)

    def test_a_service_for_a_host_group(self):
        result = check(
            'define hostgroup {\n hostgroup_name g\n}\n'
            'define service {\n hostgroup_name g\n service_description s\n}\n')
        self.assertEqual([], result.findings)
        self.assertEqual('g / s', result.of_type('service')[0].name)

    def test_unknown_settings_are_carried_not_refused(self):
        result = check('define host {\n host_name h\n made_up_setting 1\n}\n')
        self.assertEqual([], result.findings)
        self.assertEqual('1', result.get('host', 'h').attrs['made_up_setting'])

    def test_a_template_is_not_a_valid_reference_target(self):
        found = self.codes(
            'define host {\n name t\n register 0\n}\n'
            'define host {\n host_name h\n parents t\n}\n')
        self.assertEqual([('undefined-reference', 7)], found)


if __name__ == '__main__':
    unittest.main()
