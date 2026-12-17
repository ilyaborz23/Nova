"""Run once before deployment. Legacy databases must already be at migration 020."""
import hashlib
from pathlib import Path
import re

from utils.dal import DAL

DIRECTORY = Path(__file__).with_name("migrations")


def migrate(db, directory=DIRECTORY):
    files = sorted(directory.glob("*.sql"))
    if not files:
        raise RuntimeError("No migration files packaged")
    lock = "nova.schema"
    if db.get_scalar("SELECT GET_LOCK(%s, 30) AS acquired", (lock,))["acquired"] != 1:
        raise RuntimeError("Migration lock unavailable")
    try:
        db.get_scalar("SELECT id FROM businesses LIMIT 1")
        db.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            version INT PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            checksum CHAR(64) NOT NULL,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB""")
        applied = {r["version"]: r for r in db.get_table(
            "SELECT version, filename, checksum FROM schema_migrations")}
        pending = []
        for version, path in enumerate(files, 21):
            if not re.fullmatch(f"{version:03d}_[a-z0-9_]+[.]sql", path.name):
                raise RuntimeError(f"Expected migration {version:03d}, found {path.name}")
            sql = path.read_text(encoding="utf-8").strip()
            checksum = hashlib.sha256(sql.encode()).hexdigest()
            if version in applied:
                row = applied[version]
                if row["filename"] != path.name or row["checksum"] != checksum:
                    raise RuntimeError(f"Changed migration: {path.name}")
            else:
                pending.append((version, path.name, checksum, sql))

        # MySQL DDL commits implicitly. Each file must contain one retry-safe statement.
        for version, name, checksum, sql in pending:
            print(f"Applying {name}", flush=True)
            db.execute(sql)
            db.execute("INSERT INTO schema_migrations (version, filename, checksum) VALUES (%s,%s,%s)",
                       (version, name, checksum))
        print(f"Nova migrations complete: {len(pending)} applied", flush=True)
    finally:
        db.get_scalar("SELECT RELEASE_LOCK(%s)", (lock,))


if __name__ == "__main__":
    connection = DAL(pooled=False)
    try:
        migrate(connection)
    finally:
        connection.close()
