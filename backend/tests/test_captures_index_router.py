"""Pruebas del endpoint que lista las capturas guardadas."""

from datetime import datetime

import httpx
import pytest
from bson import ObjectId
from fastapi import FastAPI

from app.api.v1.routers import captures_index
from app.api.v1.routers.captures_index import router_captures

pytestmark = pytest.mark.anyio


class FakeCursor:
    """Cursor de MongoDB con documentos fijos."""

    def __init__(self, documents: list[dict]) -> None:
        self._documents = documents

    async def to_list(self, length: int) -> list[dict]:
        return self._documents[:length]


class FakeCollection:
    """Colección que guarda la última consulta recibida."""

    def __init__(self, documents: list[dict]) -> None:
        self._documents = documents
        self.query: dict | None = None

    def find(self, query: dict) -> FakeCursor:
        self.query = query
        return FakeCursor(self._documents)


async def test_lista_capturas_con_su_id(monkeypatch: pytest.MonkeyPatch) -> None:
    object_id = ObjectId()
    collection = FakeCollection([{
        "_id": object_id,
        "filename": "Capture_icmp_20261214_081347_860f2eb9.pcap",
        "filepath": "captures/Capture_icmp_20261214_081347_860f2eb9.pcap",
        "protocol": "icmp",
        "packet_count": 20,
        "captured_at": datetime(2026, 12, 14, 8, 13, 47),
    }])
    monkeypatch.setattr(captures_index, "capture_collection", collection)
    app = FastAPI()
    app.include_router(router_captures)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/captures/", params={"protocol": "icmp"})

    assert response.status_code == 200
    [capture] = response.json()
    assert capture["id"] == str(object_id)
    assert "_id" not in capture
    assert capture["filename"] == "Capture_icmp_20261214_081347_860f2eb9.pcap"
    assert collection.query == {"protocol": "icmp"}
