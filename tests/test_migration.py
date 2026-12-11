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
            CREATE TABLE tables (id INTEGER PRIMARY KEY, number INTEGER);
            CREATE TABLE accounts (id INTEGER PRIMARY KEY, table_id INTEGER, status TEXT, closed_at DATETIME);
            CREATE TABLE payments (id INTEGER PRIMARY KEY, account_id INTEGER, created_at DATETIME);
            INSERT INTO tables VALUES (7, 27);
            INSERT INTO accounts VALUES (30, 7, 'CLOSED', NULL);
            INSERT INTO payments VALUES (31, 30, NULL);
        """)
    env = {**os.environ, "BARFLOW_DATA_DIR": str(tmp_path)}
    command = [sys.executable, "-c", "from backend.setup import initialize_schema; initialize_schema()"]
    subprocess.run(command, check=True, env=env, cwd=root, timeout=20)
    subprocess.run(command, check=True, env=env, cwd=root, timeout=20)

    with closing(sqlite3.connect(db_path)) as migrated:
        assert migrated.execute("PRAGMA user_version").fetchone() == (5,)
        assert migrated.execute("SELECT id, username, must_change_password FROM users").fetchall() == [
            (42, "legado", 0)
        ]
        assert migrated.execute("SELECT table_number FROM payments").fetchone() == (27,)
        assert migrated.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    (snapshot,) = (tmp_path / "backups").glob("pre-v0-*.db")
    restored_path = tmp_path / "restored.db"
    with closing(sqlite3.connect(snapshot)) as copy, closing(sqlite3.connect(restored_path)) as restored:
        copy.backup(restored)
        assert restored.execute("PRAGMA user_version").fetchone() == (0,)
        assert restored.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert restored.execute("SELECT id, username FROM users").fetchall() == [(42, "legado")]


def test_restart_keeps_committed_records_and_discards_interrupted_write(tmp_path):
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "BARFLOW_DATA_DIR": str(tmp_path)}
    code = """
import os
import sqlite3
from backend.setup import initialize_schema
from backend.database import DB_PATH

initialize_schema()
connection = sqlite3.connect(DB_PATH)
connection.execute('PRAGMA journal_mode=WAL')
connection.execute('INSERT INTO tables(number, active) VALUES (1, 1)')
connection.commit()
connection.execute('INSERT INTO tables(number, active) VALUES (2, 1)')
os._exit(23)
"""
    child = subprocess.run([sys.executable, "-c", code], env=env, cwd=root, timeout=20)
    assert child.returncode == 23
    with closing(sqlite3.connect(tmp_path / "barflow.db")) as recovered:
        assert recovered.execute("SELECT number FROM tables").fetchall() == [(1,)]
        assert recovered.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_manual_backup_restore_and_invalid_input(tmp_path):
    root = Path(__file__).resolve().parents[1]
    active = tmp_path / "active"
    env = {**os.environ, "BARFLOW_DATA_DIR": str(active)}
    subprocess.run(
        [sys.executable, "-c", "from backend.setup import initialize_schema; initialize_schema()"],
        env=env, cwd=root, check=True, timeout=20,
    )
    destination = tmp_path / "copies"
    with closing(sqlite3.connect(active / "barflow.db")) as db:
        db.execute("INSERT INTO tables(number, active) VALUES (11, 1)")
        db.commit()
        db.execute("INSERT INTO tables(number, active) VALUES (12, 1)")
        subprocess.run([sys.executable, "scripts/backup.py", "--destino", destination],
                       env=env, cwd=root, check=True, timeout=20)
    (snapshot,) = destination.glob("*.db")
    restored = tmp_path / "restored"
    command = [sys.executable, "scripts/restaurar.py", snapshot, "--destino", restored]
    subprocess.run(command, env=env, cwd=root, check=True, timeout=20)
    assert subprocess.run(command, env=env, cwd=root, timeout=20).returncode != 0
    with closing(sqlite3.connect(restored / "barflow.db")) as db:
        assert db.execute("SELECT number FROM tables").fetchall() == [(11,)]

    invalid = tmp_path / "invalid.db"
    invalid.write_bytes(b"arquivo invalido")
    rejected = tmp_path / "rejected"
    assert subprocess.run([sys.executable, "scripts/restaurar.py", invalid, "--destino", rejected],
                          env=env, cwd=root, timeout=20).returncode != 0
    assert not rejected.exists()
