"""Health check publico, sem dados do estabelecimento ou detalhes internos."""
import shutil

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from .database import DATA_DIR, get_db
from .models import User
from .permissions import Permission
from .security import require

router = APIRouter()


@router.get('/health', tags=['monitoramento'])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text('SELECT 1')).scalar_one()
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail='Serviço indisponível') from None
    return {'status': 'ok'}


@router.get("/api/diagnostics")
def diagnostics(user: User = Depends(require(Permission.AUDIT)), db: Session = Depends(get_db)):
    connection = db.connection()
    return {
        "database": "ok",
        "schema_version": connection.exec_driver_sql("PRAGMA user_version").scalar_one(),
        "journal_mode": connection.exec_driver_sql("PRAGMA journal_mode").scalar_one(),
        "foreign_keys": bool(connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()),
        "free_storage_mib": shutil.disk_usage(DATA_DIR).free // (1024 * 1024),
    }
