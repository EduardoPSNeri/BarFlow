"""Cópias consistentes e verificadas do banco operacional."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile


def open_readonly(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def verify_database(connection: sqlite3.Connection) -> None:
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("A cópia do banco falhou na verificação de integridade.")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("A cópia do banco contém referências inválidas.")


def backup_database(source: Path, target: Path) -> Path:
    if source.resolve() == target.resolve() or target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, prefix=".barflow-", delete=False) as file:
        temporary = Path(file.name)
    try:
        with closing(open_readonly(source)) as original, closing(sqlite3.connect(temporary)) as copy:
            original.backup(copy)
            verify_database(copy)
        # Publica a cópia pronta e recusa sobrescrever, inclusive em corrida.
        target.hardlink_to(temporary)
    finally:
        temporary.unlink()
    return target
