"""Cria e verifica uma cópia consistente do SQLite, inclusive com o servidor aberto."""

import argparse
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.backup import backup_database
from backend.database import DATA_DIR, DB_PATH


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destino", type=Path, default=DATA_DIR / "backups")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    try:
        target = backup_database(DB_PATH, args.destino / f"barflow-{stamp}.db")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Falha de backup: {error}\n")
    print("Backup verificado:", target)


if __name__ == "__main__":
    main()
