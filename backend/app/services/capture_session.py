"""Sección de captura: coordina GNS3, el lector PCAP, el filtro y el guardado."""

import asyncio
import logging
from collections.abc import AsyncGenerator, Sequence
from contextlib import aclosing
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID, uuid4

from scapy.packet import Packet

from app.schemas import CaptureIndex, CaptureRequest, Protocols
from .gns3_client import Gns3Error
from .packet_analysis import (
    dissect_packet,
    matches_protocol,
    summarize_packet,
)
from .pcap_stream import PcapStreamParser, RawPacket

logger = logging.getLogger(__name__)


class CaptureStatus(StrEnum):
    """Estados del ciclo de vida de una sesión."""

    PENDING = "pending"
    RUNNING = "running"
    FINISHED = "finished"
    FAILED = "failed"


class EventName(StrEnum):
    """Tipos de evento que la sesión publica para la interfaz."""

    PACKET = "packet"
    CAPTURE_FINISHED = "capture_finished"
    CAPTURE_ERROR = "capture_error"

TERMINAL_EVENTS = frozenset({EventName.CAPTURE_FINISHED, EventName.CAPTURE_ERROR})

@dataclass(frozen=True, slots=True)
class SessionEvent:
    """Evento publicado por una sesión."""

    name: EventName
    data: dict[str, Any]


class CaptureSource(Protocol):
    """Origen de los paquetes (la API de GNS3 o un simulador)."""

    async def start_capture(self, project_id: str, link_id: str) -> None:
        ...

    async def stop_capture(self, project_id: str, link_id: str) -> None:
        ...

    def stream_pcap(
        self, project_id: str, link_id: str
    ) -> AsyncGenerator[bytes, None]:
        ...


class CaptureSink(Protocol):
    """Destino donde se guarda el resultado de la captura."""

    async def save(
        self,
        *,
        session_id: UUID,
        protocol: Protocols,
        packets: Sequence[Packet],
        captured_at: datetime,
    ) -> CaptureIndex | None: ...


class CaptureSession:
    """Una captura en curso: lee, filtra, publica eventos y guarda."""

    def __init__(
        self,
        request: CaptureRequest,
        source: CaptureSource,
        sink: CaptureSink,
    ) -> None:
        self.id: UUID = uuid4()
        self.status = CaptureStatus.PENDING
        # Su tamaño está acotado: a lo sumo `request.packets` (<= 100)
        # eventos de paquete más uno final.
        self.events: asyncio.Queue[SessionEvent] = asyncio.Queue()
        self._request = request
        self._source = source
        self._sink = sink
        self._packets: list[Packet] = []
        self._stop_event = asyncio.Event()

    @property
    def packet_count(self) -> int:
        """Cantidad de paquetes que cumplen el filtro hasta ahora."""
        return len(self._packets)

    @property
    def link_key(self) -> tuple[UUID, UUID]:
        """Identifica el enlace (proyecto y enlace) que captura la sesión."""
        return self._request.project_id, self._request.link_id

    @property
    def is_active(self) -> bool:
        """Indica si la sesión aún no termina."""
        return self.status in (CaptureStatus.PENDING, CaptureStatus.RUNNING)

    def request_stop(self) -> None:
        """Pide detener la captura; no espera a que termine."""
        self._stop_event.set()

    async def run(self) -> None:
        """Ejecuta la captura completa y publica sus eventos."""
        self.status = CaptureStatus.RUNNING
        captured_at = datetime.now(UTC)
        try:
            await self._source.start_capture(self._project_id, self._link_id)
            try:
                await self._read_until_done()
            finally:
                await self._stop_source()
            index = await self._save(captured_at)
        except Exception as error:  # Límite de la tarea: no debe perderses
            logger.exception("La capture %s falló.", self.id)
            self.status = CaptureStatus.FAILED
            self._publish(EventName.CAPTURE_ERROR, {"message": str(error)})
            return

        self.status = CaptureStatus.FINISHED
        self._publish(
            EventName.CAPTURE_FINISHED,
            {
                "session_id": str(self.id),
                "packet_count": self.packet_count,
                "filename": index.filename if index else None,

            },
        )

    @property
    def _project_id(self) -> str:
        return str(self._request.project_id)

    @property
    def _link_id(self) -> str:
        return str(self._request.link_id)

    async def _read_until_done(self) -> None:
        """Lee el flujo hasta el límite, el fin del flujo o la parada."""
        consumer = asyncio.create_task(self._consume())
        stopper = asyncio.create_task(self._stop_event.wait())
        try:
            await asyncio.wait(
                {consumer, stopper}, return_when=asyncio.FIRST_COMPLETED
            )
            if consumer.done():
                consumer.result()  # Propaga los errores del consumidor
        finally:
            for task in (consumer, stopper):
                task.cancel()
            await asyncio.gather(consumer, stopper, return_exceptions=True)

    async def _consume(self) -> None:
        """Convierte el flujo PCAP en paquetes y los procesa."""
        parser = PcapStreamParser()
        stream = self._source.stream_pcap(self._project_id, self._link_id)
        async with aclosing(stream):
            async for chunk in stream:
                raw_packets = parser.feed(chunk)
                header = parser.header
                if header is None:
                    continue
                for raw in raw_packets:
                    if self._process(raw, header.link_type):
                        return

    def _process(self, raw: RawPacket, link_type: int) -> bool:
        """Procesa un paquete; devuelve `True` si se alcanzó el límite."""
        packet = dissect_packet(raw, link_type)
        if not matches_protocol(packet, self._request.protocol):
            return False
        self._packets.append(packet)
        summary = summarize_packet(len(self._packets), raw, packet)
        self._publish(EventName.PACKET, summary.model_dump())
        return len(self._packets) >= self._request.packets

    async def _stop_source(self) -> None:
        """Detiene la captura en GNS3 sin ocultar el error original."""
        try:
            await self._source.stop_capture(self._project_id, self._link_id)
        except Gns3Error:
            logger.warning(
                "No se pudo detener la captura %s en GNS3.", self.id, exc_info=True
            )

    async def _save(self, captured_at: datetime) -> CaptureIndex | None:
        """Guarda la captura si hubo paquetes."""
        if not self._packets:
            return None
        return await self._sink.save(
            session_id=self.id,
            protocol=self._request.protocol,
            packets=self._packets,
            captured_at=captured_at,
        )

    def _publish(self, name: EventName, data: dict[str, Any]) -> None:
        self.events.put_nowait(SessionEvent(name, data))
