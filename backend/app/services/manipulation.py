"""Manipulación de las capturas guardadas.

Une el índice de MongoDB, los archivos PCAP y el motor de edición
(:mod:`app.services.packet_editor`). Es *sin estado*: cada operación lee
la captura, trabaja y termina; el frontend manda en cada petición todos
los cambios que quiere probar o guardar.

La captura original nunca se modifica. Guardar crea un **PCAP derivado**:
una captura nueva con todos los paquetes de la original, en la que los
editados llevan los bytes nuevos y el resto, los bytes y la marca de
tiempo originales.

Borrar una captura quita su documento y su archivo. Las capturas derivadas
de ella se conservan: su documento deja de apuntar a la original
(``source_capture_id`` pasa a ``None``) y guarda su nombre en
``source_filename``.
"""

import asyncio
import logging
import re
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from bson import ObjectId
from bson.errors import InvalidId

from app.schemas import Protocols
from app.schemas.manipulation import (
    DeletedCaptureResponse,
    DerivedCaptureResponse,
    PacketDetail,
    PacketEdit,
    PacketPage,
)

from .packet_analysis import dissect_packet, summarize_packet
from .packet_editor import FieldChange, PacketEditor, PreviewResult, Severity
from .packet_editor.model import Issue
from .pcap_file import build_pcap, parse_pcap, with_data
from .pcap_stream import PcapFormatError, PcapHeader, RawPacket

logger = logging.getLogger(__name__)

NS_PER_SECOND = 1_000_000_000
# Sufijo que se agrega al nombre al guardar; se quita antes de agregar otro
# para que editar un derivado no alargue el nombre cada vez.
_DERIVED_SUFFIX = re.compile(r"(_edit_\d{8}_\d{6}_[0-9a-f]{4})+$")


class ManipulationError(Exception):
    """Base de los errores de manipulación; ``str(error)`` va al usuario."""


class CaptureNotFoundError(ManipulationError):
    """La captura no existe en el índice o su archivo ya no está."""


class PacketNotFoundError(ManipulationError):
    """La captura no tiene un paquete con ese número."""


class CaptureFileError(ManipulationError):
    """El archivo de la captura no se pudo leer."""


class NothingToSaveError(ManipulationError):
    """Los cambios no modifican ningún paquete."""


class EditRejectedError(ManipulationError):
    """Algún cambio es inválido, por lo que no se guardó nada.

    :ivar issues: Errores de cada paquete rechazado, por número.
    """

    def __init__(self, issues: dict[int, list[Issue]]) -> None:
        numbers = ", ".join(str(n) for n in sorted(issues))
        super().__init__(
            f"Hay cambios inválidos en los paquetes {numbers}. No se guardó nada."
        )
        self.issues = issues


class CaptureCollection(Protocol):
    """Lo mínimo que se necesita de la colección de capturas."""

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None: ...

    async def insert_one(self, document: dict[str, Any]) -> Any: ...

    async def delete_one(self, query: dict[str, Any]) -> Any: ...

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]) -> Any: ...


@dataclass(frozen=True, slots=True)
class CaptureFile:
    """El archivo PCAP de una captura, listo para descargarse.

    :ivar path: Ruta del archivo, dentro de la carpeta de capturas.
    :ivar filename: Nombre con el que se descarga (el del índice).
    """

    path: Path
    filename: str


@dataclass(frozen=True, slots=True)
class CapturePackets:
    """Los paquetes de una captura, sin representar.

    :ivar filename: Nombre del archivo (el del índice).
    :ivar link_type: Tipo de enlace del PCAP (1 = Ethernet).
    :ivar packets: Paquetes en orden, con su marca de tiempo.
    """

    filename: str
    link_type: int
    packets: list[RawPacket]


class _Capture:
    """Una captura leída: su documento, su encabezado PCAP y sus paquetes."""

    def __init__(
        self, document: dict[str, Any], header: PcapHeader, packets: list[RawPacket]
    ) -> None:
        self.document = document
        self.header = header
        self.packets = packets
        self.id = str(document["_id"])

    def packet(self, number: int) -> RawPacket:
        if not 1 <= number <= len(self.packets):
            raise PacketNotFoundError(
                f"La captura tiene {len(self.packets)} paquetes; "
                f"el {number} no existe."
            )
        return self.packets[number - 1]


class ManipulationService:
    """Lista, representa, prueba cambios y guarda PCAP derivados."""

    def __init__(
        self,
        directory: Path,
        collection: CaptureCollection,
        editor: PacketEditor | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._directory = directory
        self._collection = collection
        self._editor = editor or PacketEditor()
        self._clock = clock

    # --- Consultas ----------------------------------------------------

    async def page(self, capture_id: str, offset: int, limit: int) -> PacketPage:
        """Una página de la tabla de paquetes de la captura."""
        capture = await self._load(capture_id)
        rows = [
            summarize_packet(
                number, raw, dissect_packet(raw, capture.header.link_type)
            )
            for number, raw in enumerate(
                capture.packets[offset : offset + limit], start=offset + 1
            )
        ]
        return PacketPage(
            capture_id=capture.id,
            filename=capture.document["filename"],
            protocol=Protocols(capture.document["protocol"]),
            total=len(capture.packets),
            offset=offset,
            limit=limit,
            packets=rows,
        )

    async def detail(self, capture_id: str, number: int) -> PacketDetail:
        """Un paquete por capas, tal como se capturó."""
        capture = await self._load(capture_id)
        raw = capture.packet(number)
        return PacketDetail(
            number=number,
            timestamp=raw.timestamp_ns / NS_PER_SECOND,
            issues=self._editor.validate(raw.data),
            packet=self._editor.dissect(raw.data),
        )

    async def preview(
        self, capture_id: str, number: int, changes: Sequence[FieldChange]
    ) -> PreviewResult:
        """Resultado de aplicar cambios a un paquete, sin guardar nada."""
        capture = await self._load(capture_id)
        return self._editor.apply(capture.packet(number).data, changes).result

    async def file(self, capture_id: str) -> CaptureFile:
        """El archivo de la captura tal como está guardado, para descargarlo.

        No se lee ni se reconstruye: la descarga lleva los mismos bytes
        que el disco (encabezado global, marcas de tiempo y paquetes).

        :raises CaptureNotFoundError: Si la captura o su archivo no existen.
        """
        document, path = await self._locate(capture_id)
        if not await asyncio.to_thread(path.is_file):
            raise CaptureNotFoundError(
                "El archivo de la captura ya no existe en el servidor."
            )
        return CaptureFile(path=path, filename=Path(document["filename"]).name)

    async def packets(self, capture_id: str) -> CapturePackets:
        """Los paquetes de la captura tal como están guardados, para reenviarlos.

        :raises CaptureNotFoundError: Si la captura o su archivo no existen.
        :raises CaptureFileError: Si el archivo no se puede leer.
        """
        capture = await self._load(capture_id)
        return CapturePackets(
            filename=Path(capture.document["filename"]).name,
            link_type=capture.header.link_type,
            packets=capture.packets,
        )

    # --- Borrado ------------------------------------------------------

    async def delete(self, capture_id: str) -> DeletedCaptureResponse:
        """Borra una captura: su documento en MongoDB y su archivo PCAP.

        El orden evita dejar un documento que apunte a un archivo borrado:

        1. se quita el documento (la captura deja de aparecer en la lista);
        2. las capturas derivadas de ella se actualizan: ``source_capture_id``
           pasa a ``None`` y ``source_filename`` guarda el nombre de la
           original, para saber de dónde salieron;
        3. se borra el archivo. Si ya no existía, no pasa nada; si no se
           puede borrar, queda en la carpeta y solo se registra en el log.

        Un reenvío en curso no se ve afectado: carga los paquetes en
        memoria antes de empezar.

        :param capture_id: ID del documento de la captura.
        :returns: La captura borrada y cuántas derivadas se actualizaron.
        :raises CaptureNotFoundError: Si la captura no existe.
        """
        document, path = await self._locate(capture_id)
        filename = Path(document["filename"]).name
        await self._collection.delete_one({"_id": document["_id"]})
        updated = await self._collection.update_many(
            {"source_capture_id": capture_id},
            {"$set": {"source_capture_id": None, "source_filename": filename}},
        )
        try:
            await asyncio.to_thread(path.unlink, missing_ok=True)
        except OSError:
            logger.warning("No se pudo borrar el archivo %s.", path, exc_info=True)
        return DeletedCaptureResponse(
            id=capture_id, filename=filename, derived_updated=updated.modified_count
        )

    # --- Guardado -----------------------------------------------------

    async def save(
        self, capture_id: str, edits: Sequence[PacketEdit]
    ) -> DerivedCaptureResponse:
        """Crea un PCAP derivado con los cambios pedidos.

        :param edits: Cambios por paquete; cada número aparece una vez.
        :raises EditRejectedError: Si algún cambio es inválido; no se
            escribe nada.
        :raises NothingToSaveError: Si ningún paquete queda distinto.
        """
        capture = await self._load(capture_id)
        replaced: dict[int, bytes] = {}
        rejected: dict[int, list[Issue]] = {}
        for edit in edits:
            raw = capture.packet(edit.number)
            outcome = self._editor.apply(raw.data, edit.changes)
            if outcome.data is None:
                rejected[edit.number] = [
                    i for i in outcome.result.issues if i.severity is Severity.ERROR
                ]
            elif outcome.data != raw.data:
                replaced[edit.number] = outcome.data
        if rejected:
            raise EditRejectedError(rejected)
        if not replaced:
            raise NothingToSaveError(
                "Los cambios no modifican ningún paquete; no hay nada que guardar."
            )

        packets = [
            with_data(raw, replaced[number]) if number in replaced else raw
            for number, raw in enumerate(capture.packets, start=1)
        ]
        return await self._write_derived(capture, packets, sorted(replaced))

    async def _write_derived(
        self, capture: _Capture, packets: list[RawPacket], modified: list[int]
    ) -> DerivedCaptureResponse:
        now = self._clock()
        stem = _DERIVED_SUFFIX.sub("", Path(capture.document["filename"]).stem)
        filename = f"{stem}_edit_{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:4]}.pcap"
        path = self._directory / filename
        content = build_pcap(capture.header, packets)
        await asyncio.to_thread(_write_file, path, content)

        document = {
            "filename": filename,
            "filepath": str(path),
            "protocol": capture.document["protocol"],
            "packet_count": len(packets),
            "captured_at": now,
            "source_capture_id": capture.id,
            "modified_packets": modified,
        }
        try:
            result = await self._collection.insert_one(dict(document))
        except Exception:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise
        return DerivedCaptureResponse(
            id=str(result.inserted_id),
            filename=filename,
            protocol=Protocols(document["protocol"]),
            packet_count=len(packets),
            captured_at=now,
            source_capture_id=capture.id,
            modified_packets=modified,
        )

    # --- Lectura de la captura ----------------------------------------

    async def _locate(self, capture_id: str) -> tuple[dict[str, Any], Path]:
        """Documento de la captura y la ruta de su archivo.

        :raises CaptureNotFoundError: Si el ID no es válido, no está en el
            índice o el índice apunta fuera de la carpeta de capturas.
        """
        try:
            object_id = ObjectId(capture_id)
        except (InvalidId, TypeError):
            raise CaptureNotFoundError("La captura no existe.") from None
        document = await self._collection.find_one({"_id": object_id})
        if document is None:
            raise CaptureNotFoundError("La captura no existe.")

        path = Path(document["filepath"])
        if not path.resolve().is_relative_to(self._directory.resolve()):
            # El índice solo debe apuntar a la carpeta de capturas.
            raise CaptureNotFoundError("La captura no existe.")
        return document, path

    async def _load(self, capture_id: str) -> _Capture:
        """Lee y separa en paquetes el archivo de la captura."""
        document, path = await self._locate(capture_id)
        try:
            data = await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError:
            raise CaptureNotFoundError(
                "El archivo de la captura ya no existe en el servidor."
            ) from None
        except OSError as error:
            raise CaptureFileError(f"No se pudo leer la captura: {error}.") from error
        try:
            header, packets = parse_pcap(data)
        except PcapFormatError as error:
            raise CaptureFileError(f"El archivo de la captura es inválido: {error}") from error
        return _Capture(document, header, packets)


def _write_file(path: Path, content: bytes) -> None:
    """Crea el directorio si falta y escribe el archivo (bloqueante).

    Se abre en modo exclusivo (``x``) para no pisar un archivo existente.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(content)
