"""Pruebas de los requisitos del constructor: plantillas de GNS3 e imagen del c7200."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.topology_builder import router_topology_builder
from app.core.config import AppSettings, get_app_settings
from app.services.gns3_client import Gns3Error
from app.services.router_image import find_router_image
from app.services.topology_deploy import TopologyDeployService

pytestmark = pytest.mark.anyio

ALL_TEMPLATES = ["c7200", "Ethernet switch", "Ethernet hub", "VPCS"]


class TemplatesGns3:
    """GNS3 falso que solo lista plantillas (o falla al hacerlo)."""

    def __init__(self, names: list[str], fails: bool = False) -> None:
        self.names = names
        self.fails = fails

    async def list_templates(self) -> list[dict[str, Any]]:
        if self.fails:
            raise Gns3Error("No se pudo comunicar con GNS3.")
        return [{"name": name, "template_id": name} for name in self.names]


# --- Búsqueda de la imagen ------------------------------------------------

def test_finds_the_first_c7200_image(tmp_path: Path) -> None:
    (tmp_path / "LEEME.txt").write_text("otro archivo")
    (tmp_path / "C7200-b.image").write_bytes(b"b")
    (tmp_path / "c7200-adventerprisek9-mz.124-24.T5.image").write_bytes(b"imagen")

    image = find_router_image(tmp_path)

    assert image is not None
    assert image.filename == "C7200-b.image"  # orden alfabético, sin distinguir mayúsculas
    assert image.size == 1


def test_no_image_or_no_folder(tmp_path: Path) -> None:
    (tmp_path / "LEEME.txt").write_text("sin imagen")
    (tmp_path / "c7200-carpeta").mkdir()

    assert find_router_image(tmp_path) is None
    assert find_router_image(tmp_path / "no-existe") is None


# --- Plantillas que faltan -----------------------------------------------

async def test_missing_templates() -> None:
    complete = TopologyDeployService(TemplatesGns3(ALL_TEMPLATES))
    without_router = TopologyDeployService(TemplatesGns3(ALL_TEMPLATES[1:]))
    renamed = TopologyDeployService(TemplatesGns3(["c7200 (copia)", *ALL_TEMPLATES[1:]]))

    assert await complete.missing_templates() == []
    assert await without_router.missing_templates() == ["c7200"]
    assert await renamed.missing_templates() == ["c7200"]  # el nombre debe ser exacto


# --- API ------------------------------------------------------------------

async def _call(gns3: TemplatesGns3, image_dir: Path, url: str) -> httpx.Response:
    app = FastAPI()
    app.state.topology_deploy_service = TopologyDeployService(gns3)
    app.include_router(router_topology_builder)
    app.dependency_overrides[get_app_settings] = lambda: AppSettings(router_image_dir=image_dir)
    register_error_handlers(app)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get(url)


async def test_requirements_without_router_but_with_image(tmp_path: Path) -> None:
    (tmp_path / "c7200.image").write_bytes(b"1234")

    response = await _call(TemplatesGns3(ALL_TEMPLATES[1:]), tmp_path,
                           "/api/topology-builder/requirements")

    assert response.status_code == 200
    assert response.json() == {
        "missing_templates": ["c7200"],
        "router_image": {"filename": "c7200.image", "size": 4},
    }


async def test_requirements_when_gns3_does_not_answer(tmp_path: Path) -> None:
    response = await _call(TemplatesGns3([], fails=True), tmp_path,
                           "/api/topology-builder/requirements")

    # no se sabe qué falta: la vista no bloquea nada por eso
    assert response.json() == {"missing_templates": None, "router_image": None}


async def test_router_image_download(tmp_path: Path) -> None:
    (tmp_path / "c7200-adventerprisek9-mz.124-24.T5.image").write_bytes(b"\x7fELF imagen")

    response = await _call(TemplatesGns3(ALL_TEMPLATES), tmp_path,
                           "/api/topology-builder/router-image")

    assert response.status_code == 200
    assert response.content == b"\x7fELF imagen"
    assert "c7200-adventerprisek9-mz.124-24.T5.image" in response.headers["content-disposition"]


async def test_router_image_missing(tmp_path: Path) -> None:
    response = await _call(TemplatesGns3(ALL_TEMPLATES), tmp_path,
                           "/api/topology-builder/router-image")

    assert response.status_code == 404
    assert response.json() == {"detail": "Esta instalación no trae la imagen del router c7200."}
