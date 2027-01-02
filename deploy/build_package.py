"""Arma el paquete de instalación local de ESCOMPack (un archivo .zip).

El paquete lleva el código de la aplicación, no imágenes de Docker: en el
equipo del usuario, ``Instalar.bat`` construye las imágenes la primera vez
(necesita internet unos minutos). Así no hace falta ninguna cuenta ni
registro de imágenes.

Solo entran archivos que git conoce (versionados o nuevos sin ignorar):
``.env``, ``gns3.mk``, ``venv``, ``node_modules``, las capturas y las
cachés nunca viajan, aunque estén en la carpeta. Además se arma con una
lista de inclusión por carpeta: las pruebas, la documentación y la
configuración de desarrollo se quedan fuera.

La única excepción es la imagen de IOS del router c7200
(``backend/descargas/c7200*``): git la ignora porque es software de Cisco
y no debe quedar en el repositorio, pero el paquete la lleva a propósito
para que la vista de topologías la ofrezca (:data:`UNTRACKED_EXTRAS`). Si
no está, el paquete se arma igual y el script lo avisa.

Estructura del .zip::

    ESCOMPack/
        docker-compose.yml        (deploy/docker-compose.yml)
        LEEME.txt                 (deploy/paquete/LEEME.txt)
        VERSION.txt               (la versión del paquete; la muestra Actualizar.bat)
        Instalar.bat, Actualizar.bat … Desinstalar.bat
        scripts/escompack.ps1
        backend/   Dockerfile, requirements.txt, app/, scripts/injector.py,
                   descargas/ (imagen del c7200)
        frontend/  Dockerfile.prod, nginx.conf, package*.json, src/, public/…

Detalles para Windows:

- ``escompack.ps1`` se escribe en UTF-8 **con BOM**: Windows PowerShell
  5.1 lee un script sin BOM como ANSI y rompería los acentos.
- Los ``.bat`` y ``LEEME.txt`` se escriben con fin de línea CRLF.

Uso, desde la raíz del repositorio::

    python3 deploy/build_package.py            # crea dist/ESCOMPack-<versión>.zip
    python3 deploy/build_package.py --version 1.0.1
"""

from __future__ import annotations

import argparse
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
"""Raíz del repositorio."""

PACKAGE_DIR = "ESCOMPack"
"""Carpeta raíz dentro del .zip."""

DEFAULT_VERSION = "1.0.0"

INCLUDED: tuple[str, ...] = (
    "backend/Dockerfile",
    "backend/.dockerignore",
    "backend/requirements.txt",
    "backend/app/",
    "backend/scripts/injector.py",
    "backend/descargas/",
    "frontend/Dockerfile.prod",
    "frontend/nginx.conf",
    "frontend/.dockerignore",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/index.html",
    "frontend/vite.config.js",
    "frontend/jsconfig.json",
    "frontend/public/",
    "frontend/src/",
)
"""Rutas del repositorio que viajan tal cual; las que terminan en ``/`` son carpetas."""

RENAMED: dict[str, str] = {
    "deploy/docker-compose.yml": "docker-compose.yml",
    "deploy/paquete/LEEME.txt": "LEEME.txt",
    "deploy/paquete/windows/escompack.ps1": "scripts/escompack.ps1",
}
"""Archivos del paquete que cambian de lugar: ruta del repositorio → ruta en el .zip."""

UNTRACKED_EXTRAS: tuple[str, ...] = ("backend/descargas/c7200*",)
"""Patrones de archivos ignorados por git que el paquete sí lleva."""

EXCLUDED_SUFFIXES = (".pyc", ".pyo")

LAUNCHERS: dict[str, str] = {
    "Instalar.bat": "instalar",
    "Actualizar.bat": "actualizar",
    "Iniciar.bat": "iniciar",
    "Detener.bat": "detener",
    "Inyector.bat": "inyector",
    "Estado.bat": "estado",
    "Exportar.bat": "exportar",
    "Desinstalar.bat": "desinstalar",
}
"""Archivos .bat de doble clic → comando de ``escompack.ps1``."""

LAUNCHER_TEMPLATE = (
    "@echo off\r\n"
    "rem ESCOMPack: llama a scripts\\escompack.ps1 (la logica vive ahi).\r\n"
    "rem -ExecutionPolicy Bypass solo para este proceso: no cambia la politica del equipo.\r\n"
    'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\\escompack.ps1" {command}\r\n'
    "echo.\r\n"
    "pause\r\n"
)
"""Contenido de cada .bat; ``%~dp0`` es la carpeta del propio .bat. Solo ASCII."""


@dataclass(frozen=True)
class PackageEntry:
    """Un archivo del paquete.

    :ivar archive_path: Ruta dentro del .zip, relativa a :data:`PACKAGE_DIR`.
    :ivar data: Contenido del archivo.
    """

    archive_path: str
    data: bytes


def git_files(root: Path) -> list[str]:
    """Lista los archivos que git conoce: versionados y nuevos sin ignorar.

    :param root: Raíz del repositorio.
    :returns: Rutas relativas con ``/``, en el orden de git.
    :raises subprocess.CalledProcessError: Si ``git ls-files`` falla.
    """
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return [name for name in result.stdout.decode().split("\0") if name]


def is_included(path: str) -> bool:
    """Indica si una ruta del repositorio entra tal cual en el paquete.

    :param path: Ruta relativa con ``/``.
    :returns: ``True`` si coincide con :data:`INCLUDED` y no es código compilado.
    """
    if path.endswith(EXCLUDED_SUFFIXES) or "__pycache__" in PurePosixPath(path).parts:
        return False
    return any(
        path.startswith(rule) if rule.endswith("/") else path == rule for rule in INCLUDED
    )


def untracked_extras(root: Path) -> list[str]:
    """Archivos de :data:`UNTRACKED_EXTRAS` que hay en el disco.

    :param root: Raíz del repositorio.
    :returns: Rutas relativas con ``/``, en orden alfabético.
    """
    return sorted(
        path.relative_to(root).as_posix()
        for pattern in UNTRACKED_EXTRAS
        for path in root.glob(pattern)
        if path.is_file()
    )


def to_crlf(data: bytes) -> bytes:
    """Convierte los fines de línea a CRLF (sin duplicar los que ya lo son).

    :param data: Texto en bytes.
    :returns: El mismo texto con ``\\r\\n``.
    """
    return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def with_bom(data: bytes) -> bytes:
    """Antepone la marca de orden de bytes de UTF-8 si falta.

    :param data: Texto UTF-8.
    :returns: El texto con BOM (``EF BB BF``) al inicio.
    """
    bom = b"\xef\xbb\xbf"
    return data if data.startswith(bom) else bom + data


def collect(root: Path, version: str = DEFAULT_VERSION) -> list[PackageEntry]:
    """Reúne todos los archivos del paquete con su contenido final.

    :param root: Raíz del repositorio.
    :param version: Versión que se escribe en ``VERSION.txt``.
    :returns: Entradas ordenadas por ruta dentro del .zip.
    :raises FileNotFoundError: Si falta un archivo de :data:`RENAMED`.
    """
    known = git_files(root)
    entries = [
        PackageEntry(path, (root / path).read_bytes())
        for path in known
        if is_included(path) and (root / path).is_file()
    ]
    entries += [PackageEntry(path, (root / path).read_bytes()) for path in untracked_extras(root)]
    for source, target in RENAMED.items():
        data = (root / source).read_bytes()
        if target.endswith(".ps1"):
            data = with_bom(to_crlf(data))
        elif target.endswith(".txt"):
            data = to_crlf(data)
        entries.append(PackageEntry(target, data))
    for name, command in LAUNCHERS.items():
        entries.append(PackageEntry(name, LAUNCHER_TEMPLATE.format(command=command).encode()))
    entries.append(PackageEntry("VERSION.txt", f"{version}\r\n".encode()))
    return sorted(entries, key=lambda entry: entry.archive_path)


def write_zip(entries: list[PackageEntry], destination: Path) -> None:
    """Escribe el .zip con todas las entradas bajo :data:`PACKAGE_DIR`.

    :param entries: Archivos del paquete.
    :param destination: Ruta del .zip; se reemplaza si ya existe.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for entry in entries:
            archive.writestr(f"{PACKAGE_DIR}/{entry.archive_path}", entry.data)


def main() -> None:
    """Punto de entrada de la línea de órdenes."""
    parser = argparse.ArgumentParser(description="Arma el paquete de instalación local.")
    parser.add_argument("--version", default=DEFAULT_VERSION, help="versión del paquete")
    parser.add_argument(
        "--output", type=Path, default=None, help="ruta del .zip (por omisión, dist/)"
    )
    args = parser.parse_args()
    destination = args.output or ROOT / "dist" / f"ESCOMPack-{args.version}.zip"
    entries = collect(ROOT, args.version)
    if not untracked_extras(ROOT):
        print("Aviso: backend/descargas/ no tiene la imagen del c7200; el paquete va sin ella.")
    write_zip(entries, destination)
    size = destination.stat().st_size / 1024
    print(f"{destination} ({len(entries)} archivos, {size:.0f} KiB)")


if __name__ == "__main__":
    main()
