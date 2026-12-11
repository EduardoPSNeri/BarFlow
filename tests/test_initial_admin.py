"""Regressões de cadastro, reinstalação e contas que exigem troca de senha."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def admin_db(tmp_path, monkeypatch):
    monkeypatch.setenv("BARFLOW_DATA_DIR", str(tmp_path))
    for name in list(sys.modules):
        if name == "backend" or name.startswith("backend."):
            del sys.modules[name]
    from backend.main import app

    with TestClient(app) as client:
        yield client


def install_admin(answers):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/criar_admin.py")],
        env={**os.environ, "PYTHONUTF8": "1"},
        input=answers,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
    )


def login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_install_and_reinstall_require_manual_password(admin_db):
    client = admin_db
    username, password, new_password = "admin-teste", "Teste1", "Teste2"
    assert install_admin("").returncode != 0
    assert login(client, "admin", "admin").status_code == 401

    first = install_admin(f"{username}\nTeste\nTeste\n{password}\n{password}\n")
    assert first.returncode == 0, first.stderr
    assert "Use de 6 a 128 caracteres" in first.stdout
    assert password not in first.stdout + first.stderr
    response = login(client, username, password)
    assert response.status_code == 200
    assert response.json()["user"]["must_change_password"] is False

    assert install_admin("").returncode != 0
    assert client.get("/api/auth/me").status_code == 200

    repeated = install_admin(f"{password}\n{password}\n{new_password}\n{new_password}\n")
    assert repeated.returncode == 0, repeated.stderr
    assert "Escolha uma senha diferente da atual." in repeated.stdout
    assert f"Senha atualizada para o administrador: {username}" in repeated.stdout
    assert new_password not in repeated.stdout + repeated.stderr
    assert client.get("/api/auth/me").status_code == 401
    assert login(client, username, password).status_code == 401
    assert login(client, username, new_password).status_code == 200



def test_windows_password_mask(admin_db, capsys):
    from scripts.criar_admin import masked_password

    # Digita sete caracteres, apaga o último e pressiona uma tecla especial e Enter.
    keys = iter("Teste1x\b\x00;\r")
    assert masked_password("Senha: ", lambda: next(keys)) == "Teste1"
    assert capsys.readouterr().err == "Senha: *******\b \b\n"

def test_legacy_administrator_forced_rotation(admin_db):
    from backend.database import SessionLocal
    from backend.models import User
    from backend.security import hash_password

    provisional = "SenhaTemporariaTeste!"
    with SessionLocal.begin() as db:
        db.add(User(username="admin", role="ADMINISTRADOR", password_hash=hash_password(provisional), must_change_password=True))
    client = admin_db
    assert login(client, "admin", "admin").status_code == 401
    response = login(client, "admin", provisional)
    assert response.status_code == 200
    assert response.json()["user"]["must_change_password"] is True
    assert client.get("/api/tables").status_code == 403
    assert client.get("/alterar-senha.html").status_code == 200

    headers = {"X-CSRF-Token": response.json()["csrf_token"]}
    for current, new in [("incorreta", "SenhaForte123!"), (provisional, provisional)]:
        payload = {"current_password": current, "new_password": new}
        assert client.post("/api/auth/change-password", json=payload, headers=headers).status_code == 400
    payload = {"current_password": provisional, "new_password": "SenhaForte123!"}
    assert client.post("/api/auth/change-password", json=payload, headers=headers).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert login(client, "admin", "SenhaForte123!").status_code == 200
    assert client.get("/api/tables").status_code == 200
