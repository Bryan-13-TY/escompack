"""Pruebas de ``deploy/build_package.py`` (paquete de instalación local).

El script vive fuera de ``backend/``: dentro del contenedor de desarrollo
(que solo monta ``backend/``) estas pruebas se saltan.
"""

import importlib.util
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "build_package.py"

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists() or shutil.which("git") is None,
    reason="necesita deploy/build_package.py y git (fuera del contenedor)",
)


@pytest.fixture(scope="module")
def build():
    """Carga el script como módulo, sin ejecutarlo."""
    spec = importlib.util.spec_from_file_location("build_package", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # @dataclass busca su módulo en sys.modules
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("backend/app/main.py", True),
        ("backend/scripts/injector.py", True),
        ("backend/Dockerfile", True),
        ("backend/descargas/LEEME.md", True),
        ("frontend/src/App.jsx", True),
        ("frontend/nginx.conf", True),
        ("backend/tests/test_injector.py", False),
        ("backend/scripts/dump_multicast.py", False),
        ("backend/.env", False),
        ("backend/app/__pycache__/main.cpython-314.pyc", False),
        ("frontend/Dockerfile", False),
        ("docs/technical_report/README.md", False),
        ("gns3.mk", False),
    ],
)
def test_is_included(build, path, expected) -> None:
    assert build.is_included(path) is expected


def test_untracked_router_image_is_found(build, tmp_path) -> None:
    folder = tmp_path / "backend" / "descargas"
    folder.mkdir(parents=True)
    (folder / "c7200-adventerprisek9.image").write_bytes(b"ios")
    (folder / "otra.image").write_bytes(b"no")

    assert build.untracked_extras(tmp_path) == ["backend/descargas/c7200-adventerprisek9.image"]
    assert build.untracked_extras(tmp_path / "vacio") == []


def test_to_crlf_does_not_double_existing_crlf(build) -> None:
    assert build.to_crlf(b"a\nb\r\nc") == b"a\r\nb\r\nc"


def test_with_bom_adds_it_once(build) -> None:
    once = build.with_bom("á".encode())
    assert once.startswith(b"\xef\xbb\xbf")
    assert build.with_bom(once) == once


def test_package_contents(build, tmp_path) -> None:
    destination = tmp_path / "paquete.zip"
    build.write_zip(build.collect(build.ROOT), destination)
    with zipfile.ZipFile(destination) as archive:
        names = set(archive.namelist())
        script = archive.read("ESCOMPack/scripts/escompack.ps1")
        launcher = archive.read("ESCOMPack/Instalar.bat")
        update = archive.read("ESCOMPack/Actualizar.bat")
        version = archive.read("ESCOMPack/VERSION.txt")
    assert "ESCOMPack/docker-compose.yml" in names
    assert "ESCOMPack/LEEME.txt" in names
    assert "ESCOMPack/backend/app/main.py" in names
    assert "ESCOMPack/frontend/package-lock.json" in names
    assert all(not name.endswith((".env", ".pcap", ".pyc")) for name in names)
    assert not any("/tests/" in name or "node_modules" in name for name in names)
    # Windows PowerShell 5.1 necesita el BOM para leer los acentos
    assert script.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in launcher and launcher.isascii()
    assert b"escompack.ps1\" instalar" in launcher
    assert b"escompack.ps1\" actualizar" in update
    assert version == b"1.0.0\r\n"


def test_package_images_are_named_by_project(build) -> None:
    """Las imágenes construidas no llevan ``image:`` fijo.

    Así Compose las nombra con el proyecto (``escompack-local-backend``) y
    una instalación de prueba con otro ``COMPOSE_PROJECT_NAME`` no reemplaza
    las del usuario; la única imagen con nombre es la de MongoDB.
    """
    compose = (build.ROOT / "deploy" / "docker-compose.yml").read_text(encoding="utf-8")
    images = [line.split(":", 1)[1].strip() for line in compose.splitlines()
              if line.strip().startswith("image:")]
    assert images == ["mongo:4.4"]
