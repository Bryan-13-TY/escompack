"""Esquemas de la API de manipulación de paquetes."""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.services.packet_editor.model import FieldChange, Issue, PacketView

from .capture_request import Protocols
from .packet_summary import PacketSummary


class PacketPage(BaseModel):
    """Una página de la lista de paquetes de una captura.

    :ivar total: Paquetes que tiene la captura completa.
    :ivar offset: Posición (desde 0) del primer paquete de la página.
    """

    capture_id: str
    filename: str
    protocol: Protocols
    total: int
    offset: int
    limit: int
    packets: list[PacketSummary]


class PacketDetail(BaseModel):
    """Un paquete representado por capas, con las advertencias que ya trae.

    :ivar number: Posición del paquete en la captura, desde 1.
    :ivar timestamp: Marca de tiempo en segundos desde la época Unix.
    :ivar issues: Advertencias del paquete tal como se capturó.
    """

    number: int = Field(ge=1)
    timestamp: float
    issues: list[Issue]
    packet: PacketView


class PreviewRequest(BaseModel):
    """Cambios que se quieren probar sobre un paquete, sin guardar nada."""

    changes: list[FieldChange] = Field(max_length=200)


class PacketEdit(BaseModel):
    """Cambios de un paquete dentro de una petición de guardado."""

    number: int = Field(ge=1)
    changes: list[FieldChange] = Field(min_length=1, max_length=200)


class SaveRequest(BaseModel):
    """Paquetes a modificar para crear un PCAP derivado."""

    edits: list[PacketEdit] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _unique_numbers(self) -> "SaveRequest":
        numbers = [edit.number for edit in self.edits]
        if len(numbers) != len(set(numbers)):
            raise ValueError("Cada paquete solo puede aparecer una vez.")
        return self


class DeletedCaptureResponse(BaseModel):
    """Captura recién borrada.

    :ivar id: ID que tenía la captura.
    :ivar filename: Nombre de su archivo, ya borrado.
    :ivar derived_updated: Capturas derivadas de ella que se conservan y
        ya no apuntan a la original.
    """

    id: str
    filename: str
    derived_updated: int


class DerivedCaptureResponse(BaseModel):
    """PCAP derivado recién creado.

    :ivar source_capture_id: Captura de la que se partió; no se modifica.
    :ivar modified_packets: Números (desde 1) de los paquetes que cambiaron.
    """

    id: str
    filename: str
    protocol: Protocols
    packet_count: int
    captured_at: datetime
    source_capture_id: str
    modified_packets: list[int]
