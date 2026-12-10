"""Provisiona uma senha provisória exclusiva ou substitui a antiga senha padrão."""

import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import SessionLocal
from backend.models import AuthSession, User
from backend.security import hash_password, verify_password
from backend.setup import initialize_schema


def main():
    initialize_schema()
    with SessionLocal.begin() as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        user = db.query(User).filter_by(username="admin").first()
        legacy = user and user.role == "ADMINISTRADOR" and verify_password(user.password_hash, "admin")
        if not legacy:
            if db.query(User).filter_by(role="ADMINISTRADOR").first():
                print("Administrador existente preservado. Nenhuma senha foi alterada.")
                return
            if user:
                sys.exit("Usuário admin pertence a outro perfil. Resolva o conflito localmente.")
            user = User(username="admin", role="ADMINISTRADOR")
            db.add(user)
        else:
            db.query(AuthSession).filter_by(user_id=user.id).update({"revoked": True})
        provisional = secrets.token_urlsafe(18)
        user.password_hash = hash_password(provisional)
        user.must_change_password = True

    print("Usuário: admin")
    print("Senha provisória: " + provisional)
    print("A TROCA DE SENHA É OBRIGATÓRIA NO PRIMEIRO ACESSO.")


if __name__ == "__main__":
    main()
