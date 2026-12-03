import os
import sqlite3
from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("BARFLOW_DATA_DIR", str(ROOT / "data"))).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "barflow.db"
engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False, "timeout": 20},
)


@event.listens_for(engine, "connect")
def enable_sqlite(dbapi_conn, _):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=20000")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db(request: Request):
    with SessionLocal() as db:
        # Adquira a reserva de escrita antes das leituras que decidem a operação.
        # Em WAL, consultas continuam podendo ler durante a escrita.
        begin = (
            "BEGIN IMMEDIATE"
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}
            else "BEGIN"
        )
        try:
            db.connection().exec_driver_sql(begin)
        except OperationalError as error:
            code = getattr(error.orig, "sqlite_errorcode", 0) or 0
            if code & 0xFF in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}:
                raise HTTPException(
                    503, "Banco ocupado. Aguarde e tente novamente."
                ) from error
            raise
        yield db
