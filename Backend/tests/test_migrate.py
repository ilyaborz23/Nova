from shutil import copytree

import pytest
from mysql.connector import Error

from migrate import DIRECTORY, migrate


def test_migrations(dal, tmp_path):
    files = copytree(DIRECTORY, tmp_path / "sql")
    migrate(dal, files)
    migrate(dal, files)
    rows = dal.get_table("SELECT version FROM schema_migrations ORDER BY version")
    assert [r["version"] for r in rows] == list(range(21, 21 + len(list(files.glob("*.sql")))))
    next_file = files / f"{21 + len(rows):03d}_invalid.sql"
    next_file.write_text("INVALID SQL", encoding="utf-8")
    with pytest.raises(Error):
        migrate(dal, files)
    assert dal.get_table("SELECT version FROM schema_migrations ORDER BY version") == rows
    assert dal.get_scalar("SELECT IS_FREE_LOCK('nova.schema') AS available")["available"]
    (files / "021_rate_limits.sql").write_text("SELECT 1", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Changed migration"):
        migrate(dal, files)
