#!/usr/bin/env python3
"""Find the program's former name in the documents people read and in the program itself.   python3 tools/name_check.py

The name became ScratchBird Studio on 31 December 2026. File names, settings and format names keep the old one until they are renamed by plan, so words
inside code are not looked at in documents. In program text the names in ``KEPT`` stay, because saved work and existing set-ups use them. Records of the past keep the name they were written with (``HISTORY``), and so do the
notation patch notes, whose exact text is recorded by fingerprint. ``ALLOWED`` lists the sentences that must say it.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WHERE = ['*.md', '*.rst', 'LICENSE', 'NOTICE', 'website/*.html', 'tools/website/pages', '.github/ISSUE_TEMPLATE', 'docs/en_US/conf.py']
HISTORY = {'AGENTS.md', 'DEVELOPER-ERGONOMICS-AUDIT-2026-10-27.md', 'docs/ALPHA400_FINDINGS.md', 'docs/RETIRED_DOCUMENTS.md', 'docs/STATUS_REPORT.md', 'docs/NOTATION_TOOLS.md',
           'docs/DOCUMENTATION_STATUS.md', 'docs/en_US/implementation_status_history.rst', 'docs/en_US/release_notes.rst'}
ALLOWED = re.compile(r'former(?:ly|\s+name)|was\s+(?:called|named)|renamed|still\s+show|until\s+31\s+December\s+2026|Is\s+this\s+ScratchRobin|ScratchRobin\s+became|before\s+that\s+CDEadmin'
                     r'|begin\s+with|former names|earlier\s+name|so\s+they\s+show', re.I)
OLD = re.compile(r'\bScratch ?Robin\b|\bRobin\b|\bCDE ?Admin (?:is|can|has|supports)\b|\bCDE Admin\b')
CODE = re.compile(r'^```.*?^```|^~~~.*?^~~~|``.+?``|`[^`\n]+`|https?://\S+|\]\([^)]*\)|(?:href|src|class|id)="[^"]*"|\bassets/\S+|\S*[/_@.]scratchrobin\S*|\bscratchrobin[-_.@/]\S*', re.S | re.M)

PROGRAM = ['*.py', '*.js', '*.jsx', '*.ts', '*.tsx', '*.json', '*.html', '*.sh', '*.toml', '*.po', '*.pot', '*.css', '*.scss']
KEPT = re.compile(r'SCRATCHROBIN_\w+|__SCRATCHROBIN\w*|GLOBAL_ROBIN_SCENE_CACHE|X-ScratchRobin-Device-Token|(?:DCAware)?RoundRobin\w*|\(\?:ScratchBird Studio\|ScratchRobin\)|for name in \(.ScratchBird Studio., .ScratchRobin.\)')
FORMER = re.compile(r'Scratch ?Robin|(?<![A-Za-z])Robin(?![a-z])|[a-z]Robin(?=[A-Z])|(?<![\w-])ROBIN(?![\w-])')
# These say the former name on purpose: this check, the record of the rename, tests of it, past evidence, and the website texts that explain it.
PROGRAM_HISTORY = re.compile(r'^(tools/name_check\.py|tools/tests/test_name_check\.py|tools/website/|tools/status_report/settings\.json|website/|docs/|tools/dependency_patches/|.*/static/vendor/|runtime/node_modules/'
                             r'|tools/status_report/records/|tools/cdeadmin_mysql_tablespace_qualification\.py|.*_dialect_[\d_]+\.json$'
                             # the word as sample data (the line above: dated evidence, and a tool whose fingerprint is in it)
                             r'|tools/cdeadmin_(?:firebird_index_editor|mongodb_collation|mongodb_collection_collation)_gate\.py|tools/tests/test_(?:cdeadmin_firebird_expressions|health_engine|user_configuration_database)\.py)')


# Owner direction 2027-01-01: public text names the projects in full. SBStudio is a technical name, and Weaver became ScratchBird Collaboration.
# The pages of the status report are made from files that are looked at themselves, and made again only from committed code.
SHORT = re.compile(r'\bSBStudio\b|\bSBNotation\b|\b(?:Scratch)?Weaver\b')
EXPLAINED = re.compile(r'program file|for\s+technical names|was called Weaver|formerly Weaver|ScratchWeaver\'s|standalone open tree in|commercial Weaver|ScratchWeaver checkout', re.I)


def blank(match: re.Match) -> str:
    return re.sub(r'[^\n]', ' ', match[0])


def leftovers(name: str, text: str) -> list[str]:
    plain = CODE.sub(blank, text)
    if name.endswith('.rst'):                           # a literal block: the indented lines after a line that ends in "::"
        plain = re.sub(r'(?m)(?:::|^\.\. code-block::.*)\n\n(?:(?:[ \t]+.*)?\n)+', blank, plain)
    out = []
    for m in sorted([*OLD.finditer(plain), *(() if name.startswith('website/status/') else SHORT.finditer(plain))], key=lambda m: m.start()):
        around = plain[max(0, m.start() - 160):m.end() + 160]
        if not (EXPLAINED if SHORT.fullmatch(m[0]) else ALLOWED).search(around):
            line = plain.count('\n', 0, m.start())
            out.append('%s:%d: %s' % (name, line + 1, text.split('\n')[line].strip()[:140]))
    return out


def program() -> list[str]:
    names = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '--', *PROGRAM], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    out = []
    for name in names:
        path = ROOT / name
        if PROGRAM_HISTORY.search(name) or not path.is_file():
            continue
        text = path.read_text(encoding='utf-8', errors='replace')
        if 'obin' in text or 'ROBIN' in text:
            out += ['%s:%d: %s' % (name, n, line.strip()[:140]) for n, line in enumerate(text.split('\n'), 1) if FORMER.search(KEPT.sub('', line))]
    return out


def main() -> int:
    names = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '--', *WHERE], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    found = []
    for name in names:
        path = ROOT / name
        if name in HISTORY or name.startswith('tools/dependency_patches/ddn-') or '/static/vendor/' in name or '/tests/' in name or '/release_notes_' in name or not path.is_file():
            continue
        found += leftovers(name, path.read_text(encoding='utf-8'))
    found += program()
    print('\n'.join(found + ['%d uses of the former name to look at, in %d documents and the program text' % (len(found), len(names))]))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
