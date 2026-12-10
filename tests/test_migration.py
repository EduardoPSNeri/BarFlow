import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path


def test_previous_schema_keeps_records_and_creates_restorable_snapshot(tmp_path):
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "barflow.db"
    with closing(sqlite3.connect(db_path)) as old:
        old.executescript("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY, username VARCHAR(60), password_hash VARCHAR(255),
                role VARCHAR(20), active BOOLEAN
            );
            INSERT INTO users VALUES (42, 'legado', 'hash-sintetico', 'CAIXA', 1);
        """)
    env = {**os.environ, "BARFLOW_DATA_DIR": str(tmp_path)}
    command = [sys.executable, "-c", "from backend.setup import initialize_schema; initialize_schema()"]
    subprocess.run(command, check=True, env=env, cwd=root, timeout=20)
    subprocess.run(command, check=True, env=env, cwd=root, timeout=20)

    with closing(sqlite3.connect(db_path)) as migrated:
        assert migrated.execute("PRAGMA user_version").fetchone() == (2,)
        assert migrated.execute("SELECT id, username, must_change_password FROM users").fetchall() == [
            (42, "legado", 0)
        ]
        assert migrated.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    (snapshot,) = (tmp_path / "backups").glob("pre-v0-*.db")
    restored_path = tmp_path / "restored.db"
    with closing(sqlite3.connect(snapshot)) as copy, closing(sqlite3.connect(restored_path)) as restored:
        copy.backup(restored)
        assert restored.execute("PRAGMA user_version").fetchone() == (0,)
        assert restored.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert restored.execute("SELECT id, username FROM users").fetchall() == [(42, "legado")]
