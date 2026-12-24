"""Esquemas de la API de reenvío de paquetes a GNS3."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MAX_INTERVAL_MS = 60_000


class TimingMode(StrEnum):
    """Cómo se espacian los paquetes al reenviarlos.

    - ``original``: con las mismas pausas que hubo entre ellos al capturarlos.
    - ``interval``: con una pausa fija de ``interval_ms`` entre uno y otro.
    """

    ORIGINAL = "original"
    INTERVAL = "interval"


class JobState(StrEnum):
    """Etapas de un reenvío.

    ``preparing`` (crear el Cloud temporal y su enlace) → ``sending`` →
    ``finished``, ``failed`` o ``cancelled``.
    """

    PREPARING = "preparing"
    SENDING = "sending"
    FINISHED = "finished"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_final(self) -> bool:
        """Si el reenvío ya terminó (bien, mal o cancelado)."""
        return self in {JobState.FINISHED, JobState.FAILED, JobState.CANCELLED}


class TargetPort(BaseModel):
    """Puerto de un nodo al que se puede conectar el Cloud temporal.

    :ivar adapter_number: Adaptador del puerto (como lo numera GNS3).
    :ivar port_number: Puerto dentro del adaptador.
    :ivar name: Nombre visible, por ejemplo ``Ethernet0`` o ``e0``.
    :ivar free: Si no tiene enlace; solo a un puerto libre se puede reenviar.
    """

    model_config = ConfigDict(frozen=True)

    adapter_number: int
    port_number: int
    name: str
    free: bool


class TargetNode(BaseModel):
    """Nodo de un proyecto abierto que puede recibir el reenvío.

    :ivar node_id: Identificador del nodo.
    :ivar name: Nombre visible.
    :ivar node_type: Tipo de GNS3 (``vpcs``, ``qemu``, ``ethernet_switch``…).
    :ivar started: Si está iniciado; uno detenido descartaría las tramas.
    :ivar ports: Puertos Ethernet del nodo.
    """

    model_config = ConfigDict(frozen=True)

    node_id: UUID
    name: str
    node_type: str
    started: bool
    ports: list[TargetPort]


class ForwardRequest(BaseModel):
    """Pedido de reenvío.

    :ivar capture_id: Captura de la que salen los paquetes.
    :ivar project_id: Proyecto de GNS3 (abierto) de destino.
    :ivar node_id: Nodo de destino.
    :ivar adapter_number: Adaptador del puerto libre de destino.
    :ivar port_number: Puerto libre de destino.
    :ivar selection: Paquetes a mandar, por ejemplo ``"1-3, 7"``; vacío o
        ``None`` manda toda la captura.
    :ivar timing: Cómo se espacian los paquetes.
    :ivar interval_ms: Pausa entre paquetes con ``timing = interval``.
    """

    model_config = ConfigDict(frozen=True)

    capture_id: str
    project_id: UUID
    node_id: UUID
    adapter_number: int = Field(ge=0)
    port_number: int = Field(ge=0)
    selection: str | None = Field(default=None, max_length=500)
    timing: TimingMode = TimingMode.ORIGINAL
    interval_ms: int = Field(default=100, ge=0, le=MAX_INTERVAL_MS)


class ForwardJobInfo(BaseModel):
    """Estado de un reenvío, para seguir su avance.

    :ivar job_id: Identificador del reenvío.
    :ivar capture_id: Captura de origen.
    :ivar filename: Nombre de la captura.
    :ivar target: Destino legible, por ejemplo ``PC1 Ethernet0``.
    :ivar state: Etapa en que va.
    :ivar total: Paquetes por mandar.
    :ivar sent: Paquetes ya mandados.
    :ivar estimated_seconds: Duración prevista del envío según el ritmo.
    :ivar error: Motivo, si falló.
    :ivar warning: Aviso que no impidió el envío (p. ej. no se pudo borrar
        el Cloud temporal).
    :ivar created_at: Cuándo se pidió.
    :ivar finished_at: Cuándo terminó, o ``None`` si sigue.
    """

    job_id: str
    capture_id: str
    filename: str
    target: str
    state: JobState
    total: int
    sent: int
    estimated_seconds: float
    error: str | None = None
    warning: str | None = None
    created_at: datetime
    finished_at: datetime | None = None
