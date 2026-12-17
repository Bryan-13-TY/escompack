"""Esquemas de las respuestas del módulo de topologías de GNS3."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Gns3Status(BaseModel):
    """Estado de la conexión del backend con GNS3.

    Attributes:
        connected: Siempre `True`: si GNS3 no responde, el endpoint
            devuelve 502.
        version: Versión del servidor de GNS3, por ejemplo `2.2.54`.
    """

    model_config = ConfigDict(frozen=True)

    connected: Literal[True]
    version: str


class ProjectInfo(BaseModel):
    """Proyecto de GNS3 que el usuario puede elegir.

    Attributes:
        project_id: Identificador del proyecto.
        name: Nombre visible del proyecto.
        status: `opened` si está abierto en GNS3, `closed` si no.
    """

    model_config = ConfigDict(frozen=True)

    project_id: UUID
    name: str
    status: Literal["opened", "closed"]


class LinkInfo(BaseModel):
    """Enlace de un proyecto abierto, listo para elegirse en un `select`.

    Attributes:
        link_id: Identificador del enlace.
        label: Texto legible, por ejemplo `PC1 e0 ↔ SW1 e0`.
        capturable: Si se puede iniciar una captura ahora mismo.
        blocked_reason: Motivo por el que no se puede capturar, o `None`.
    """

    model_config = ConfigDict(frozen=True)

    link_id: UUID
    label: str
    capturable: bool
    blocked_reason: str | None
