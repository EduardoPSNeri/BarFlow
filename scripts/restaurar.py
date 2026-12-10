"""Restaura uma cópia BarFlow em um diretório novo, para conferência isolada."""

import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.backup import backup_database, open_readonly, verify_database

REQUIRED_TABLES = {"users", "tables", "accounts", "order_items", "payments", "products", "cash_shifts"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--destino", type=Path, required=True)
    args = parser.parse_args()
    try:
        with closing(open_readonly(args.backup)) as source:
            verify_database(source)
            tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not REQUIRED_TABLES <= tables:
                raise ValueError("O arquivo não contém o esquema operacional do BarFlow.")
        args.destino.mkdir(parents=True, exist_ok=False)
        target = backup_database(args.backup, args.destino / "barflow.db")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Restauração interrompida: {error}\n")
    print("Cópia restaurada e verificada:", target)


if __name__ == "__main__":
    main()
