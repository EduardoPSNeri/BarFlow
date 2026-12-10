"""Configura o primeiro administrador ou substitui a antiga senha padrão."""

import argparse
import secrets
import sys
from getpass import getpass
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import SessionLocal
from backend.models import AuthSession, User
from backend.schemas import UserIn
from backend.security import hash_password, verify_password
from backend.setup import initialize_schema

PRESERVED = "Administrador existente preservado. Nenhuma senha foi alterada."


def admin_state(db):
    administrator = db.query(User).filter_by(username="admin", role="ADMINISTRADOR").first()
    if administrator and verify_password(administrator.password_hash, "admin"):
        return administrator, True
    return db.query(User).filter_by(role="ADMINISTRADOR").first(), False


def read_password(prompt):
    if sys.stdin.isatty():
        return getpass(prompt)
    # Em automação, o instalador recebe as respostas por um pipe privado.
    return input(prompt)


def prompt_credentials(legacy_username=None):
    while True:
        username = legacy_username or input("Nome de usuário do administrador: ").strip()
        password = read_password("Senha do administrador (12 a 128 caracteres): ")
        confirmation = read_password("Confirme a senha: ")
        if password != confirmation:
            print("As senhas não coincidem. Tente novamente.")
            continue
        if not password.strip():
            print("Escolha uma senha com caracteres além de espaços.")
            continue
        try:
            return UserIn(username=username, password=password, role="ADMINISTRADOR")
        except ValidationError:
            print("Use um usuário de 3 a 60 caracteres (letras, números, ponto, hífen ou sublinhado) e uma senha de 12 a 128 caracteres.")


def main(interactive=False):
    initialize_schema()
    credentials = None
    if interactive:
        with SessionLocal() as db:
            administrator, legacy = admin_state(db)
            if administrator and not legacy:
                print(PRESERVED)
                return
            legacy_username = administrator.username if legacy else None
        try:
            credentials = prompt_credentials(legacy_username)
        except (EOFError, KeyboardInterrupt):
            sys.exit("Cadastro cancelado. Execute o instalador novamente para configurar o administrador.")

    with SessionLocal.begin() as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        administrator, legacy = admin_state(db)
        if administrator and not legacy:
            print(PRESERVED)
            return
        if credentials and legacy and credentials.username != administrator.username:
            sys.exit("A conta administrativa mudou. Execute novamente o instalador.")
        username = credentials.username if credentials else "admin"
        if not legacy:
            if db.query(User).filter_by(username=username).first():
                sys.exit("Nome de usuário em uso. Execute novamente o instalador e escolha outro nome.")
            administrator = User(username=username, role="ADMINISTRADOR")
            db.add(administrator)
        else:
            db.query(AuthSession).filter_by(user_id=administrator.id).update({"revoked": True})

        password = credentials.password if credentials else secrets.token_urlsafe(18)
        administrator.password_hash = hash_password(password)
        administrator.must_change_password = not interactive

    if interactive:
        print(f"Administrador cadastrado: {username}")
    else:
        print("Usuário: admin")
        print("Senha provisória: " + password)
        print("A TROCA DE SENHA É OBRIGATÓRIA NO PRIMEIRO ACESSO.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interativo", action="store_true", help="Solicita usuário e senha no terminal.")
    main(interactive=parser.parse_args().interativo)
