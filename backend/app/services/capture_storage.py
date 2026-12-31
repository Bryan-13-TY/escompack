"""Almacenamiento de capturas: archivo PCAP en disco e índice en MongoDB."""

import asyncio
import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from scapy.packet import Packet
from scapy.utils import wrpcap

from app.schemas import CaptureIndex, Protocols

logger = logging.getLogger(__name__)


class CaptureIndexError(Exception):
    """El PCAP se escribió, pero no se pudo registrar en MongoDB.

    El archivo se conserva: los paquetes de una captura no se pueden volver
    a capturar, y así al menos se pueden abrir en Wireshark.

    :ivar filename: Nombre del archivo que quedó en la carpeta de capturas.
    """

    def __init__(self, filename: str, cause: Exception) -> None:
        super().__init__(
            f"La captura se guardó en el archivo «{filename}», pero no se pudo "
            f"registrar en la base de datos ({cause}), así que no aparecerá en "
            "la lista de capturas. Puedes abrir el archivo con Wireshark."
        )
        self.filename = filename


class DocumentCollection(Protocol):
    """Lo mínimo que se necesita de una colección de MongoDB."""

    async def insert_one(self, document: dict[str, Any]) -> Any:
        ...


class CaptureStorage:
    """Guarda cada captura como archivo PCAP y como documento indexado."""

    def __init__(self, directory: Path, collection: DocumentCollection) -> None:
        self._directory = directory
        self._collection = collection

    async def save(
        self,
        *,
        session_id: UUID,
        protocol: Protocols,
        packets: Sequence[Packet],
        captured_at: datetime,
    ) -> CaptureIndex | None:
        """Escribe el PCAP y su índice; devuelve `None` si no hay paquetes.

        :raises CaptureIndexError: Si MongoDB rechaza el documento; el PCAP
            ya escrito se conserva.
        """
        if not packets:
            return None

        filename = (
            f"Capture_{protocol.value}_{captured_at:%Y%m%d_%H%M%S}"
            f"_{session_id.hex[:8]}.pcap"
        )
        path = self._directory / filename
        await asyncio.to_thread(self._write_pcap, path, packets)

        index = CaptureIndex(
            filename=filename,
            filepath=str(path),
            protocol=protocol,
            packet_count=len(packets),
            captured_at=captured_at,
        )
        document = index.model_dump()
        document["protocol"] = protocol.value
        try:
            await self._collection.insert_one(document)
        except Exception as error:
            # el PCAP se queda: sin él, los paquetes se perderían para siempre
            logger.exception("No se pudo registrar la captura %s en MongoDB.", filename)
            raise CaptureIndexError(filename, error) from error
        return index

    def _write_pcap(self, path: Path, packets: Sequence[Packet]) -> None:
        """Crea el directorio si falta y escribe el archivo (bloqueante)."""
        self._directory.mkdir(parents=True, exist_ok=True)
        wrpcap(str(path), list(packets))
