"""Pruebas de los endpoints de topologías."""

from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.topology import router_topology
from app.services.gns3_client import Gns3Error
from app.services.topology import TopologyService
from tests.fakes import SAMPLE_PROJECT_ID, FakeTopologySource, build_sample_source

pytestmark = pytest.mark.anyio


def _client(source: FakeTopologySource) -> httpx.AsyncClient:
    app = FastAPI()
    app.state.topology_service = TopologyService(source)
    app.include_router(router_topology)
    register_error_handlers(app)
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


async def test_list_projects() -> None:
    async with _client(build_sample_source()) as client:
        response = await client.get("/api/gns3/projects")

    assert response.status_code == 200
    assert response.json() == [
        {"project_id": SAMPLE_PROJECT_ID, "name": "Lab", "status": "opened"}
    ]


async def test_list_links_returns_labels_and_state() -> None:
    async with _client(build_sample_source(pc2_status="stopped")) as client:
        response = await client.get(f"/api/gns3/projects/{SAMPLE_PROJECT_ID}/links")

    links = response.json()
    assert [link["label"] for link in links] == ["PC1 e0 ↔ SW1 e0", "PC2 e0 ↔ SW1 e1"]
    assert [link["capturable"] for link in links] == [True, False]


async def test_closed_project_returns_409_with_message() -> None:
    async with _client(build_sample_source(status="closed")) as client:
        response = await client.get(f"/api/gns3/projects/{SAMPLE_PROJECT_ID}/links")

    assert response.status_code == 409
    assert "cerrado" in response.json()["detail"]


async def test_open_project() -> None:
    source = build_sample_source(status="closed")
    async with _client(source) as client:
        response = await client.post(f"/api/gns3/projects/{SAMPLE_PROJECT_ID}/open")

    assert response.status_code == 200
    assert response.json()["status"] == "opened"


async def test_unknown_project_returns_404() -> None:
    async with _client(build_sample_source()) as client:
        response = await client.get(f"/api/gns3/projects/{uuid4()}/links")

    assert response.status_code == 404


async def test_invalid_project_id_returns_422() -> None:
    async with _client(build_sample_source()) as client:
        response = await client.get("/api/gns3/projects/no-es-un-uuid/links")

    assert response.status_code == 422


async def test_gns3_failure_returns_502_without_leaking_details() -> None:
    source = build_sample_source()

    async def broken() -> list:
        raise Gns3Error("No se pudo contactar con GNS3: secreto interno")

    source.list_projects = broken
    async with _client(source) as client:
        response = await client.get("/api/gns3/projects")

    assert response.status_code == 502
    assert "secreto" not in response.json()["detail"]


async def test_status_returns_gns3_version() -> None:
    async with _client(build_sample_source()) as client:
        response = await client.get("/api/gns3/status")

    assert response.status_code == 200
    assert response.json() == {"connected": True, "version": "2.2.54"}


async def test_status_returns_502_when_gns3_does_not_answer() -> None:
    source = build_sample_source()

    async def broken() -> str:
        raise Gns3Error("GNS3 respondió 401: credenciales inválidas", status_code=401)

    source.get_version = broken
    async with _client(source) as client:
        response = await client.get("/api/gns3/status")

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "No se pudo comunicar con GNS3. Comprueba que esté abierto."
    )


async def test_close_project() -> None:
    source = build_sample_source()
    async with _client(source) as client:
        response = await client.post(f"/api/gns3/projects/{SAMPLE_PROJECT_ID}/close")

    assert response.status_code == 200
    assert response.json()["status"] == "closed"


async def test_close_project_with_capture_returns_409() -> None:
    async with _client(build_sample_source(capturing=True)) as client:
        response = await client.post(f"/api/gns3/projects/{SAMPLE_PROJECT_ID}/close")

    assert response.status_code == 409
    assert "captura activa" in response.json()["detail"]
