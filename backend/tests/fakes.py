"""Dobles de prueba compartidos: origen y destino de captura simulados."""

import asyncio
import struct
from collections.abc import AsyncGenerator, Sequence
from datetime import datetime
from uuid import UUID

from scapy.packet import Packet

from app.schemas.capture_index import CaptureIndex
from app.schemas.capture_request import Protocols
from app.services.gns3_client import Gns3Error

# Cabecera global de un PCAP vacío (little-endian, Ethernet).
PCAP_GLOBAL_HEADER = b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)


class FakeSource:
    """Simula la API de GNS3 con fragmentos de PCAP predefinidos."""

    def __init__(
        self,
        chunks: list[bytes],
        *,
        hang: bool = False,
        fail_start: bool = False,
    ) -> None:
        self._chunks = chunks
        self._hang = hang
        self._fail_start = fail_start
        self.calls: list[str] = []

    async def start_capture(self, project_id: str, link_id: str) -> None:
        self.calls.append("start")
        if self._fail_start:
            raise Gns3Error("GNS3 respondió 409: enlace ocupado")

    async def stop_capture(self, project_id: str, link_id: str) -> None:
        self.calls.append("stop")

    async def stream_pcap(
        self, project_id: str, link_id: str
    ) -> AsyncGenerator[bytes, None]:
        for chunk in self._chunks:
            yield chunk
            await asyncio.sleep(0)
        if self._hang:
            await asyncio.Event().wait()  # Enlace sin más tráfico.


class FakeSink:
    """Registra cuántos paquetes se guardaron en cada llamada."""

    def __init__(self) -> None:
        self.saved: list[int] = []

    async def save(
        self,
        *,
        session_id: UUID,
        protocol: Protocols,
        packets: Sequence[Packet],
        captured_at: datetime,
    ) -> CaptureIndex | None:
        self.saved.append(len(packets))
        return CaptureIndex(
            filename="captura.pcap",
            filepath="/tmp/captura.pcap",
            protocol=protocol,
            packet_count=len(packets),
            captured_at=captured_at,
        )
