"""Cria e verifica uma cópia consistente do SQLite, inclusive com o servidor aberto."""

import argparse
import sqlite3
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.backup import backup_database
from backend.database import DATA_DIR, DB_PATH


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destino", type=Path, default=DATA_DIR / "backups")
    parser.add_argument("--reter", type=int, default=None, metavar="N",
                        help="Conserva N cópias desta rotina após verificar a cópia nova.")
    args = parser.parse_args(argv)
    if args.reter is not None and args.reter < 1:
        parser.error("--reter deve ser pelo menos 1.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    try:
        target = backup_database(DB_PATH, args.destino / f"barflow-{stamp}.db")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Falha de backup: {error}\n")
    print("Backup verificado:", target)
    if args.reter is not None:
        copies = sorted(
            (path for path in args.destino.iterdir()
             if path.is_file() and re.fullmatch(r"barflow-\d{8}-\d{6}-\d{6}\.db", path.name)),
            reverse=True,
        )
        for older in copies[args.reter:]:
            older.unlink()


if __name__ == "__main__":
    main()
