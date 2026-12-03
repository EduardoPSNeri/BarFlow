"""Cria admin/admin provisório somente na primeira instalação.
Acesso operacional permanece bloqueado até a troca da senha no navegador.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import SessionLocal
from backend.models import User
from backend.security import hash_password
from backend.setup import initialize_schema

initialize_schema()
with SessionLocal() as db:
    if db.query(User).filter_by(role="ADMINISTRADOR").first():
        print("Administrador existente preservado. Nenhuma senha foi alterada.")
    elif db.query(User).filter_by(username="admin").first():
        sys.exit(
            "Usuario admin ja existe com outro perfil. Resolva o conflito manualmente."
        )
    else:
        db.add(
            User(
                username="admin",
                role="ADMINISTRADOR",
                password_hash=hash_password("admin"),
                must_change_password=True,
            )
        )
        db.commit()
        print("Usuario provisório criado: admin / admin")
        print("A TROCA DE SENHA É OBRIGATÓRIA NO PRIMEIRO ACESSO.")
