"""Ciclo de vida da instalação do BarFlow pelo pacote Windows."""

import argparse
import ctypes
import hashlib
import hmac
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from secrets import token_urlsafe

from scripts.iniciar_barflow import find_app_browser

ROOT = Path(__file__).resolve().parents[1]
LEGACY_DATA = ROOT / "data"
HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}/login.html"
CONTROL_PATH = "/_barflow/desktop"
STARTUP_TIMEOUT = 30
TOKEN_VARIABLE = "BARFLOW_DESKTOP_TOKEN"
INSTALLATION = hashlib.sha256(os.path.normcase(str(ROOT)).encode("utf-8")).hexdigest()
BACKGROUND = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def configure():
    configured = os.environ.get("BARFLOW_DATA_DIR")
    if configured:
        folder = Path(configured)
    elif (LEGACY_DATA / "barflow.db").is_file():
        folder = LEGACY_DATA
    else:
        folder = Path(os.environ["LOCALAPPDATA"]) / "BarFlow"
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["BARFLOW_DATA_DIR"] = str(folder)
    # O modo Desktop sempre atende uma base local.
    os.environ.pop("BARFLOW_CLOUD_DEMO", None)
    os.environ.pop("BARFLOW_ADMIN_PASSWORD", None)
    return folder


@contextmanager
def serialize_launches(folder):
    from msvcrt import LK_NBLCK, LK_UNLCK, locking

    with (folder / "desktop.lock").open("a+b") as lock:
        deadline = time.monotonic() + 2 * STARTUP_TIMEOUT + 5
        while True:
            lock.seek(0)
            try:
                locking(lock.fileno(), LK_NBLCK, 1)
                break
            except OSError as error:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Outra abertura do BarFlow ainda está em andamento.") from error
                time.sleep(0.2)
        try:
            yield
        finally:
            lock.seek(0)
            locking(lock.fileno(), LK_UNLCK, 1)


def port_in_use():
    try:
        with socket.create_connection((HOST, PORT), timeout=0.5):
            return True
    except OSError:
        return False


def get_token(folder):
    try:
        return (folder / "desktop.token").read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return ""


def call_control(token, method="GET"):
    if not token:
        return None
    connection = http.client.HTTPConnection(HOST, PORT, timeout=1)
    try:
        # Primeiro verifique que o ouvinte conhece o segredo local.
        nonce = token_urlsafe(24)
        connection.request("GET", CONTROL_PATH, headers={"X-BarFlow-Nonce": nonce})
        probe = connection.getresponse()
        proof = probe.getheader("X-BarFlow-Proof", "")
        probe.read(8192)
        expected = hmac.digest(token.encode(), nonce.encode(), "sha256").hex()
        if probe.status != 204 or not hmac.compare_digest(proof.encode(), expected.encode()):
            return None

        connection.request(method, CONTROL_PATH, headers={"Authorization": f"Bearer {token}"})
        response = connection.getresponse()
        if response.status == 204 and method == "DELETE":
            return True
        if response.status == 200 and method == "GET":
            info = json.loads(response.read(8192))
            if isinstance(info, dict) and isinstance(info.get("installation"), str):
                return info
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        connection.close()
    return None


def stop_server(token):
    if not call_control(token, "DELETE"):
        raise RuntimeError("O BarFlow não confirmou o encerramento.")
    deadline = time.monotonic() + STARTUP_TIMEOUT
    while time.monotonic() < deadline:
        if not port_in_use():
            return
        time.sleep(0.2)
    raise RuntimeError("O BarFlow ainda está encerrando. Tente novamente.")


def ensure_server(folder):
    token = get_token(folder)
    running = call_control(token)
    if running:
        if running["installation"] == INSTALLATION:
            return
        raise RuntimeError("Outra instalação do BarFlow está ativa. Execute Instalar.bat na versão desejada.")
    if port_in_use():
        raise RuntimeError("A porta local 8000 está ocupada. Feche a instância anterior ou o programa que usa essa porta.")

    if not token:
        token = token_urlsafe(32)
        temporary = folder / "desktop.tmp"
        temporary.write_text(token, encoding="ascii")
        temporary.replace(folder / "desktop.token")

    log_path = folder / "servidor.log"
    with log_path.open("ab") as output:
        process = subprocess.Popen(
            [str(Path(sys.executable).with_name("python.exe")), "-u", "-m", "scripts.desktop", "serve"],
            cwd=ROOT, env={**os.environ, TOKEN_VARIABLE: token},
            stdin=subprocess.DEVNULL, stdout=output, stderr=output, creationflags=BACKGROUND,
        )
    deadline = time.monotonic() + STARTUP_TIMEOUT
    while time.monotonic() < deadline and process.poll() is None:
        running = call_control(token)
        if running and running["installation"] == INSTALLATION:
            return
        time.sleep(0.2)
    raise RuntimeError(f"O BarFlow não iniciou. Consulte {log_path}.")


def serve():
    import uvicorn
    from fastapi import Request
    from fastapi.responses import JSONResponse, Response

    from backend.main import app

    token = os.environ.pop(TOKEN_VARIABLE)
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT, access_log=False))

    async def desktop_control(request: Request):
        nonce = request.headers.get("X-BarFlow-Nonce", "")
        if request.method == "GET" and 16 <= len(nonce) <= 80 and nonce.isascii():
            proof = hmac.digest(token.encode(), nonce.encode(), "sha256").hex()
            return Response(status_code=204, headers={"X-BarFlow-Proof": proof})
        header = request.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(header, f"Bearer {token}".encode()):
            return Response(status_code=404)
        if request.method == "DELETE":
            server.should_exit = True
            return Response(status_code=204)
        return JSONResponse({"installation": INSTALLATION, "pid": os.getpid()})

    app.add_route(CONTROL_PATH, desktop_control, methods=["GET", "DELETE"])
    server.run()


def open_window(folder):
    if os.environ.get("BARFLOW_NO_BROWSER") == "1":
        return
    browser = find_app_browser()
    if browser is None:
        raise RuntimeError("Instale Microsoft Edge ou Google Chrome para abrir o BarFlow.")
    profile = folder / "janela" / browser.stem
    subprocess.Popen(
        [str(browser), f"--user-data-dir={profile}", "--no-first-run", f"--app={URL}"],
        cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=BACKGROUND,
    )


def create_shortcuts():
    launcher = ROOT / "BarFlow.exe"
    if not launcher.is_file():
        raise RuntimeError("BarFlow.exe está ausente. Extraia todos os arquivos do pacote Windows.")
    command = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
foreach ($name in @('Desktop', 'Programs')) {
    $folder = $shell.SpecialFolders.Item($name)
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $link = $shell.CreateShortcut((Join-Path $folder 'BarFlow.lnk'))
    $link.TargetPath = $env:BARFLOW_SHORTCUT_TARGET
    $link.WorkingDirectory = $env:BARFLOW_SHORTCUT_FOLDER
    $link.Description = 'Abrir BarFlow'
    $link.IconLocation = $env:BARFLOW_SHORTCUT_TARGET + ',0'
    $link.Save()
}
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        env={
            **os.environ,
            "BARFLOW_SHORTCUT_TARGET": str(launcher),
            "BARFLOW_SHORTCUT_FOLDER": str(ROOT),
        },
        check=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("install", "open", "stop", "backup", "serve"))
    action = parser.parse_args().action
    try:
        if os.name != "nt":
            raise RuntimeError("O pacote Desktop é destinado ao Windows.")
        folder = configure()
        if action == "serve":
            serve()
            return 0
        if action == "backup":
            from scripts.backup import main as backup

            backup([])
            return 0

        with serialize_launches(folder):
            if action in ("install", "stop"):
                token = get_token(folder)
                if call_control(token):
                    stop_server(token)
                if action == "stop":
                    if port_in_use() and call_control(token) is None:
                        raise RuntimeError("A porta 8000 permanece em uso. Nenhum processo externo foi encerrado.")
                    return 0
                if port_in_use():
                    raise RuntimeError("Encerre o programa que usa a porta 8000 antes de instalar o BarFlow.")
                from scripts.criar_admin import main as setup_admin

                setup_admin(interactive=True)
            elif not (folder / "barflow.db").is_file():
                raise RuntimeError("Execute Instalar.bat antes de abrir o BarFlow.")

            ensure_server(folder)
            if action == "install":
                create_shortcuts()
        open_window(folder)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        if sys.stderr is None:
            ctypes.windll.user32.MessageBoxW(None, str(error), "BarFlow", 0x10)
        else:
            print(f"BarFlow: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
