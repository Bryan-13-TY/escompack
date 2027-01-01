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
        self.sort_spec: tuple[str, int] | None = None

    def sort(self, key: str, direction: int) -> "FakeCursor":
        self.sort_spec = (key, direction)
        self._documents = sorted(
            self._documents, key=lambda d: d[key], reverse=direction < 0
        )
        return self

    async def to_list(self, length: int) -> list[dict]:
        return self._documents[:length]


class FakeCollection:
    """Colección que guarda la última consulta recibida."""

    def __init__(self, documents: list[dict]) -> None:
        self._documents = documents
        self.query: dict | None = None
        self.cursor: FakeCursor | None = None

    def find(self, query: dict) -> FakeCursor:
        self.query = query
        self.cursor = FakeCursor(self._documents)
        return self.cursor


def _capture(captured_at: datetime) -> dict:
    """Documento de captura guardado en MongoDB."""
    filename = f"Capture_icmp_{captured_at:%Y%m%d_%H%M%S}.pcap"
    return {
        "_id": ObjectId(),
        "filename": filename,
        "filepath": f"captures/{filename}",
        "protocol": "icmp",
        "packet_count": 5,
        "captured_at": captured_at,
    }


async def _get_captures(params: dict | None = None) -> httpx.Response:
    app = FastAPI()
    app.include_router(router_captures)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/api/captures/", params=params)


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
    assert "filepath" not in capture
    assert capture["filename"] == "Capture_icmp_20261214_081347_860f2eb9.pcap"
    assert collection.query == {"protocol": "icmp"}


async def test_lista_capturas_de_la_mas_reciente_a_la_mas_antigua(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # se guardan desordenadas para comprobar que el endpoint las ordena
    collection = FakeCollection([
        _capture(datetime(2026, 12, 7, 1, 30)),
        _capture(datetime(2026, 12, 14, 8, 13)),
        _capture(datetime(2026, 12, 10, 18, 45)),
    ])
    monkeypatch.setattr(captures_index, "capture_collection", collection)

    response = await _get_captures()

    assert response.status_code == 200
    assert [capture["captured_at"] for capture in response.json()] == [
        "2026-12-14T08:13:00",
        "2026-12-10T18:45:00",
        "2026-12-07T01:30:00",
    ]
    assert collection.cursor is not None
    assert collection.cursor.sort_spec == ("captured_at", -1)
    assert collection.query == {}


async def test_limit_returns_only_the_most_recent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collection = FakeCollection([
        _capture(datetime(2026, 12, 7, 1, 30)),
        _capture(datetime(2026, 12, 14, 8, 13)),
        _capture(datetime(2026, 12, 10, 18, 45)),
    ])
    monkeypatch.setattr(captures_index, "capture_collection", collection)

    response = await _get_captures({"limit": 2})

    assert response.status_code == 200
    assert [capture["captured_at"] for capture in response.json()] == [
        "2026-12-14T08:13:00",
        "2026-12-10T18:45:00",
    ]


@pytest.mark.parametrize("limit", [0, 101])
async def test_limit_out_of_range_returns_422(
    monkeypatch: pytest.MonkeyPatch, limit: int
) -> None:
    monkeypatch.setattr(captures_index, "capture_collection", FakeCollection([]))

    response = await _get_captures({"limit": limit})

    assert response.status_code == 422


async def test_derived_capture_whose_original_was_deleted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    derived = _capture(datetime(2026, 12, 14, 8, 13)) | {
        "source_capture_id": None,
        "source_filename": "Capture_icmp_20261207_013000.pcap",
        "modified_packets": [1, 3],
    }
    monkeypatch.setattr(captures_index, "capture_collection", FakeCollection([derived]))

    response = await _get_captures()

    [capture] = response.json()
    assert capture["source_capture_id"] is None
    assert capture["source_filename"] == "Capture_icmp_20261207_013000.pcap"
    assert capture["modified_packets"] == [1, 3]
