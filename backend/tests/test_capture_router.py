"""Pruebas de los endpoints de captura con un gestor simulado."""

import asyncio
import json
from collections.abc import Callable
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import Ether
from scapy.packet import Packet

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.captures import router_capture
from app.services.capture_manager import CaptureManager
from app.services.topology import ProjectClosedError
from tests.fakes import PCAP_GLOBAL_HEADER, FakeSink, FakeSource, FakeTopology

pytestmark = pytest.mark.anyio

TIMEOUT = 5.0
PROJECT_ID = str(uuid4())
LINK_ID = str(uuid4())


def _make_app(source: FakeSource, topology: FakeTopology | None = None) -> FastAPI:
    """Arma la app de pruebas con gestor y topología simulados.

    Args:
        source: Fuente PCAP simulada.
        topology: Servicio de topologías simulado; por defecto acepta todo.
    """
    app = FastAPI()
    app.state.capture_manager = CaptureManager(source, FakeSink())
    app.state.topology_service = topology or FakeTopology()
    app.include_router(router_capture)
    register_error_handlers(app)
    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


def _payload(packets: int = 5) -> dict[str, object]:
    return {
        "project_id": PROJECT_ID,
        "link_id": LINK_ID,
        "packets": packets,
        "protocol": "icmp",
    }


def _parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        if block.startswith(":"):  # Comentario de latido.
            continue
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


async def test_full_capture_flow(
    build_pcap: Callable[[list[Packet]], bytes],
) -> None:
    packets = [Ether() / IP() / ICMP(seq=n) for n in range(5)]
    app = _make_app(FakeSource([build_pcap(packets)]))

    async with _client(app) as client:
        started = await client.post("/api/capture/start", json=_payload())
        assert started.status_code == 201
        session_id = started.json()["session_id"]

        async with asyncio.timeout(TIMEOUT):
            response = await client.get(f"/api/capture/{session_id}/stream")

        status = await client.get(f"/api/capture/{session_id}/status")

    assert response.headers["content-type"].startswith("text/event-stream")
    events = _parse_sse(response.text)
    assert [name for name, _ in events] == ["packet"] * 5 + ["capture_finished"]
    assert events[0][1]["protocol"] == "icmp"
    assert status.json()["status"] == "finished"


async def test_second_start_on_same_link_returns_409() -> None:
    app = _make_app(FakeSource([PCAP_GLOBAL_HEADER], hang=True))
    try:
        async with _client(app) as client:
            first = await client.post("/api/capture/start", json=_payload())
            second = await client.post("/api/capture/start", json=_payload())
        assert first.status_code == 201
        assert second.status_code == 409
    finally:
        await app.state.capture_manager.shutdown()


async def test_start_on_closed_project_returns_409_with_message() -> None:
    topology = FakeTopology(ProjectClosedError("El proyecto «Lab» está cerrado."))
    app = _make_app(FakeSource([]), topology)

    async with _client(app) as client:
        response = await client.post("/api/capture/start", json=_payload())

    assert response.status_code == 409
    assert "cerrado" in response.json()["detail"]


async def test_invalid_request_returns_422() -> None:
    app = _make_app(FakeSource([]))
    async with _client(app) as client:
        response = await client.post("/api/capture/start", json=_payload(packets=2))
    assert response.status_code == 422


async def test_unknown_session_returns_404() -> None:
    app = _make_app(FakeSource([]))
    async with _client(app) as client:
        stop = await client.post(f"/api/capture/{uuid4()}/stop")
        stream = await client.get(f"/api/capture/{uuid4()}/stream")
    assert stop.status_code == 404
    assert stream.status_code == 404
