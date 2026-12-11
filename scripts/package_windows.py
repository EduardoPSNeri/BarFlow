"""Empacota somente os arquivos do aplicativo e as dependências Windows x64."""

import argparse
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def write_icon(destination: Path):
    png = (ROOT / "Frontend/css/barflow.png").read_bytes()
    width, height = struct.unpack_from(">II", png, 16)
    if not (0 < width <= 256 and 0 < height <= 256):
        raise ValueError("A marca do BarFlow deve caber em um ícone de até 256 px.")
    header = struct.pack("<HHHBBBBHHII", 0, 1, 1, width % 256, height % 256, 0, 0, 1, 32, len(png), 22)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(header + png)


def package(destination: Path, wheels: Path, launcher: Path):
    dependencies = sorted(wheels.glob("*.whl"))
    if not dependencies or not launcher.is_file():
        raise FileNotFoundError("Prepare as dependências Windows e compile BarFlow.exe.")

    files = [ROOT / name for name in ("Instalar.bat", "Backup.bat", "Parar.bat", "requirements.txt")]
    files.extend((ROOT / "backend").glob("*.py"))
    files.extend(
        ROOT / "scripts" / name
        for name in (
            "BarFlowLauncher.cs", "compilar_windows.ps1", "package_windows.py", "instalar_windows.ps1",
            "desktop.py", "iniciar_barflow.py", "criar_admin.py", "backup.py", "restaurar.py",
        )
    )
    files.extend((ROOT / "Frontend").glob("*.html"))
    files.extend((ROOT / "Frontend/css").glob("*.css"))
    files.extend(ROOT / "Frontend/css" / name for name in (
        "barflow.png", "barflow-icons.woff", "LICENSE-phosphor.txt",
    ))
    files.extend((ROOT / "Frontend/js").glob("*.js"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
        for path in sorted(files):
            relative = path.relative_to(ROOT).as_posix()
            if path.suffix == ".bat":
                archive.writestr(relative, path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            else:
                archive.write(path, relative)
        archive.write(launcher, "BarFlow.exe")
        archive.write(ROOT / "docs/instalacao-windows.md", "LEIA-ME.md")
        for wheel in dependencies:
            archive.write(wheel, f"wheelhouse/{wheel.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="action", required=True)
    icon = subparsers.add_parser("icon")
    icon.add_argument("destination", type=Path)
    bundle = subparsers.add_parser("zip")
    bundle.add_argument("destination", type=Path)
    bundle.add_argument("wheels", type=Path)
    bundle.add_argument("launcher", type=Path)
    args = parser.parse_args()
    if args.action == "icon":
        write_icon(args.destination)
    else:
        package(args.destination, args.wheels, args.launcher)
