"""Pruebas del almacenamiento de capturas."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import Ether
from scapy.utils import rdpcap

from app.schemas import Protocols
from app.services import CaptureStorage
from app.services.capture_storage import CaptureIndexError

pytestmark = pytest.mark.anyio

CAPTURED_AT = datetime(2026, 11, 18, 12, 0, 0, tzinfo=UTC)


class FakeCollection:
    """Colección en memoria que puede simular una falla."""

    def __init__(self, error: Exception | None = None) -> None:
        self.documents: list[dict[str, Any]] = []
        self._error = error

    async def insert_one(self, document: dict[str, Any]) -> None:
        if self._error:
            raise self._error
        self.documents.append(document)


def _packets(count: int) -> list:
    return [Ether() / IP() / ICMP(seq=n) for n in range(count)]


async def test_save_writes_pcap_and_index(tmp_path) -> None:
    collection = FakeCollection()
    storage = CaptureStorage(tmp_path / "capturas", collection)

    index = await storage.save(
        session_id=uuid4(),
        protocol=Protocols.ICMP,
        packets=_packets(3),
        captured_at=CAPTURED_AT,
    )

    assert index is not None
    assert index.filename.startswith("Capture_icmp_20261118_120000_")
    assert len(rdpcap(index.filepath)) == 3
    assert collection.documents[0]["packet_count"] == 3
    assert type(collection.documents[0]["protocol"]) is str


async def test_save_without_packets_returns_none(tmp_path) -> None:
    storage = CaptureStorage(tmp_path / "capturas", FakeCollection())

    result = await storage.save(
        session_id=uuid4(),
        protocol=Protocols.ICMP,
        packets=[],
        captured_at=CAPTURED_AT,
    )

    assert result is None
    assert not (tmp_path / "capturas").exists()


async def test_failed_index_keeps_pcap(tmp_path) -> None:
    collection = FakeCollection(error=RuntimeError("mongo caído"))
    storage = CaptureStorage(tmp_path / "capturas", collection)

    with pytest.raises(CaptureIndexError) as caught:
        await storage.save(
            session_id=uuid4(),
            protocol=Protocols.ICMP,
            packets=_packets(2),
            captured_at=CAPTURED_AT,
        )

    [kept] = (tmp_path / "capturas").glob("*.pcap")
    assert len(rdpcap(str(kept))) == 2
    assert caught.value.filename == kept.name
    assert kept.name in str(caught.value)
    assert "mongo caído" in str(caught.value)
