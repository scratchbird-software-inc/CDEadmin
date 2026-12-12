"""DuckDB 2.0's parser accepts statements (UPDATE EXTENSIONS) the 2.0.1 Python client cannot name; the editor must still run them."""
from pgadmin.cdeadmin.providers.duckdb import versions
import pytest

duckdb = pytest.importorskip('duckdb')


def test_unnamed_statement_type_is_a_plain_non_row_statement():
    connection = duckdb.connect()
    statement = connection.extract_statements('UPDATE EXTENSIONS')[0]
    # On 1.5 the type is a placeholder member; on 2.0.1 it has none. Either way it is not a row-returning statement.
    assert versions.returns_rows(statement) is False
    named = versions.statement_type(statement)
    assert named is None or named.name == '???'
    select = connection.extract_statements('SELECT 1')[0]
    assert versions.returns_rows(select) is True and versions.statement_type(select) == duckdb.StatementType.SELECT
    connection.close()
