"""Small Firebird configuration-store fixtures for gate tests."""
from pgadmin.cdeadmin.design_store.firebird_connection import open_database


def build_config(path, script):
    """Create a Firebird file and run ``script`` (``;``-separated statements).

    Each statement is committed, because Firebird cannot use a table in the
    transaction that created it.
    """
    connection, _created = open_database(path)
    try:
        for statement in script.split(';'):
            if statement.strip():
                connection.execute(statement)
                connection.commit()
    finally:
        connection.close()
    return path
