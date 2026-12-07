"""Módulo con el esquema para la captura de paquetes.

Este esquema representa la petición a la API que indica los parametros
para la captura de paquetes de red.

Clases:
    - Protocols: Enum en el que se especifican los protocolos
    soportados para la captura.
    - CaptureRequest: Clase que representa la petición con
    los parametros con la captura.
"""

from enum import Enum
from uuid import UUID

from pydantic import (
    BaseModel,
    Field,
)

class Protocols(str, Enum):
    """Enum para los protocolo soportados."""
    ARP = "arp"
    ICMP = "icmp"
    IGMP = "igmp"
    DVMRP = "dvmrp"
    PIM = "pim"
    MSDP = "msdp"
    TCP = "tcp"
    UDP = "udp"


class CaptureRequest(BaseModel):
    """Petición para iniciar la captura de un enlace de GNS3."""

    project_id: UUID
    link_id: UUID
    packets: int = Field(ge=5, le=100)
    protocol: Protocols

    model_config = {
        "json_schema_extra": {
            "example": {
                "project_id": "583f47df-8728-4909-8b8f-62fd2f857daa",
                "link_id": "7bf6c4fd-8488-4d07-ba9c-4667aa13747f",
                "packets": 1,
                "protocol": "tcp",
            }
        }
    }
