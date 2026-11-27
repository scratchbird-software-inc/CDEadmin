"""The reason codes a MariaDB refusal can carry (Decision 22). See ``visual_admin/refusal_vocabulary``.

MariaDB's own rules come first, then the MySQL-family ones that name no MySQL-only thing, then the shared
relational ones; the fixed messages of the ``mariadb`` and shared scopes are read from their registries.
``ui_descriptors/mariadb/refusals.json`` gives the sentence for each code. The codes are the MySQL family's.
"""
from pathlib import Path

from pgadmin.cdeadmin.providers.relational_refusal_codes import RELATIONAL_RULES
from pgadmin.cdeadmin.visual_admin.refusal_vocabulary import Vocabulary

from .refusal_codes import CODES, MYSQL_RULES

HERE = Path(__file__).parent
PROVIDERS = HERE.parent

# exact static message -> (code, id of the field the refusal is about)
KNOWN_MESSAGES = {}

MARIADB_RULES = (
    # what MariaDB or one of its utilities itself said
    ('native_tool_rejected', r'(?:MariaDB|Native MariaDB|Post-pack MariaDB) .+ failed \(.*\).*'),
    ('native_tool_rejected', r'(?:aria_chk|aria_pack|Post-pack aria_chk).* failed \(exit .*'),
    ('native_tool_rejected', r'MariaDB (?:innochecksum|myisamchk|myisampack) .*failed \(exit .*'),
    ('native_tool_rejected', r'mariadb-slap (?:failed with exit code .*|benchmark (?:cancelled|timed out).*)'),
    # state that moved since the review
    ('stale_listing', r'Ambiguous native server object identity in .+'),
    ('stale_listing', r'MariaDB .+ or server identity changed since review'),
    ('stale_listing', r'Application period .+ does not exist on the target table'),
    ('stale_listing', r'Target MariaDB .+ does not exist'),
    ('confirmation_mismatch', r'Confirm the exact MariaDB .+ name(?: for CREATE OR REPLACE)?'),
    ('unsupported_here', r'MariaDB storage engine .+ does not support system-versioned tables'),
    ('rule_not_met', r'Conflicting MariaDB .+'),
    ('rule_not_met', r'(?:IETF_QUOTES|ROW_FORMAT=.+|TABLESPACE option) belongs to .+, not .+'),
    ('rule_not_met', r'MariaDB option .+ belongs to .+, not .+'),
    ('rule_not_met', r'ALTER .+ modifies characteristics only.*'),
    ('rule_not_met', r'MariaDB kept .+ of .+ binary logs before .+'),
    ('rule_not_met', r'Native character conversion would lose definition text for .+'),
    ('rule_not_met', r'.+ indexes (?:cannot be declared UNIQUE|do not accept .+)'),
    ('value_required', r'.+ requires a distinct sibling trigger name'),
    ('value_required', r'.+ requires one or more column names'),
    ('choice_expected', r'.+ requires selecting a MariaDB partition_method'),
    ('choice_expected', r'Select (?:a bounded exact|a supported MariaDB .+|an existing MariaDB .+|structured MariaDB .+).*'),
    ('invalid_value', r'(?:MariaDB .+ requires (?:a valid native identifier|bounded UTF-8 text without NUL|unsigned decimal text)|.+ requires bounded UTF-8 text without NUL|Use exact bounded native decimal text for .+)'),
)

RULES = MARIADB_RULES + MYSQL_RULES + RELATIONAL_RULES

VOCABULARY = Vocabulary(
    codes=CODES, known=KNOWN_MESSAGES, rules=RULES,
    literal_files=[HERE / 'mariadb_refusal_literals.json', PROVIDERS / 'relational_refusal_literals.json'],
    wording_files=[HERE / 'mariadb_refusal_wording.json', PROVIDERS / 'relational_refusal_wording.json'])

classify = VOCABULARY.classify
literals = VOCABULARY.literals
wording = VOCABULARY.wording
describe = VOCABULARY.describe
