##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################

"""COMMENT ON for the Firebird kinds whose create and alter forms share one comment field.

Firebird stores an empty comment as no comment, so empty text sends NULL. The alter field has no default: an
alteration that does not mention the comment must not clear it.
"""

from pgadmin.cdeadmin.sdk.relational import RelationalClientError
from .mappings import identifier, literal

# Resource kind -> the native object keyword in COMMENT ON <keyword> <name> IS ...
KINDS = {'view': 'VIEW', 'trigger': 'TRIGGER', 'index': 'INDEX', 'exception': 'EXCEPTION',
         'procedure': 'PROCEDURE', 'function': 'FUNCTION'}


def statement(kind, name, description):
    if kind not in KINDS:
        raise RelationalClientError('Firebird has no comment for this object kind')
    if description is not None and not isinstance(description, str):
        raise RelationalClientError('A comment must be text')
    return ('COMMENT ON ' + KINDS[kind] + ' ' + identifier(name) + ' IS ' +
            ('NULL' if description in (None, '') else literal(description)))


def field(make, kind, creating):
    """The shared Comment field, for the provider's create or alter form."""
    help_text = ('Stored with the object (COMMENT ON ' + KINDS[kind] + '). Empty ' +
                 ('stores no comment.' if creating else 'removes the comment.'))
    item = make('description', 'Comment', 'multiline', False, help_text, '' if creating else None)
    if not creating:
        item['initial_value_path'] = ['description']
    return item
