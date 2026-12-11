"""Cadastra o primeiro administrador ou redefine sua senha quando solicitado."""

import argparse
import os
import sys
from getpass import getpass
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import SessionLocal
from backend.models import AuthSession, User
from backend.schemas import Username
from backend.security import hash_password, verify_password
from backend.setup import initialize_schema


USERNAME = TypeAdapter(Username)


def masked_password(prompt, read_character):
    print(prompt, end="", file=sys.stderr, flush=True)
    characters = []
    try:
        while True:
            character = read_character()
            if character in ("\r", "\n"):
                return "".join(characters)
            if character == "\x03":
                raise KeyboardInterrupt
            if character == "\x1a":
                raise EOFError
            if character in ("\x00", "\xe0"):
                read_character()
            elif character == "\b" and characters:
                characters.pop()
                print("\b \b", end="", file=sys.stderr, flush=True)
            elif character.isprintable():
                characters.append(character)
                print("*", end="", file=sys.stderr, flush=True)
    finally:
        print(file=sys.stderr, flush=True)


def read_password(prompt):
    if sys.stdin.isatty():
        if os.name == "nt" and sys.stderr.isatty():
            from msvcrt import getwch

            return masked_password(prompt, getwch)
        return getpass(prompt)
    # Em automação, o instalador recebe as respostas por um pipe privado.
    return input(prompt)


def select_admin(administrators):
    if len(administrators) == 1:
        return administrators[0]
    print("Administradores disponíveis: " + ", ".join(user.username for user in administrators))
    while True:
        username = input("Usuário administrador para redefinir a senha: ").strip()
        for user in administrators:
            if user.username == username:
                return user
        print("Escolha um dos administradores listados.")


def prompt_password(previous_hash=None):
    while True:
        password = read_password("Nova senha do administrador (6 a 128 caracteres): ")
        confirmation = read_password("Confirme a nova senha: ")
        if password != confirmation:
            print("As senhas não coincidem. Tente novamente.")
        elif not 6 <= len(password) <= 128 or not password.strip():
            print("Use de 6 a 128 caracteres, incluindo pelo menos um caractere além de espaços.")
        elif previous_hash and verify_password(previous_hash, password):
            print("Escolha uma senha diferente da atual.")
        else:
            return password


def prompt_username():
    while True:
        username = input("Nome de usuário do administrador: ").strip()
        try:
            return USERNAME.validate_python(username)
        except ValidationError:
            print("Use um usuário de 3 a 60 caracteres: letras, números, ponto, hífen ou sublinhado.")


def main(*, reset_existing=False):
    initialize_schema()
    with SessionLocal() as db:
        administrators = (
            db.query(User.id, User.username, User.password_hash)
            .filter_by(role="ADMINISTRADOR", active=True)
            .order_by(User.username)
            .all()
        )

    if administrators and not reset_existing:
        print("Administrador existente preservado. Nenhuma senha foi alterada.")
        return
    if reset_existing and not administrators:
        sys.exit("Nenhum administrador ativo para redefinir. Execute o instalador para cadastrar um usuário.")

    try:
        selected = select_admin(administrators) if administrators else None
        if selected:
            username = selected.username
            print(f"Defina uma nova senha para o administrador {username}.")
            password = prompt_password(selected.password_hash)
        else:
            username = prompt_username()
            password = prompt_password()
    except (EOFError, KeyboardInterrupt):
        sys.exit("Configuração cancelada. Execute o instalador novamente para definir a senha.")

    password_hash = hash_password(password)
    with SessionLocal.begin() as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        if selected:
            administrator = db.get(User, selected.id)
            if (
                not administrator
                or not administrator.active
                or administrator.role != "ADMINISTRADOR"
                or administrator.username != username
                or administrator.password_hash != selected.password_hash
            ):
                sys.exit("A conta administrativa mudou durante a instalação. Execute o instalador novamente.")
            db.query(AuthSession).filter_by(user_id=administrator.id, revoked=False).update({"revoked": True})
        else:
            if db.query(User).filter_by(role="ADMINISTRADOR", active=True).first():
                print("Administrador existente preservado. Nenhuma senha foi alterada.")
                return
            if db.query(User).filter_by(username=username).first():
                sys.exit("Nome de usuário em uso. Execute novamente o instalador e escolha outro nome.")
            administrator = User(username=username, role="ADMINISTRADOR")
            db.add(administrator)
        administrator.password_hash = password_hash
        administrator.must_change_password = False

    if selected:
        print(f"Senha atualizada para o administrador: {username}")
    else:
        print(f"Administrador cadastrado: {username}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    # Compatibilidade com as instruções de instalação anteriores.
    parser.add_argument("--interativo", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--redefinir", action="store_true", help="Redefine a senha de um administrador existente.")
    args = parser.parse_args()
    main(reset_existing=args.redefinir)
