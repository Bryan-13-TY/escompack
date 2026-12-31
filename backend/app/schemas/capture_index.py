"""Módulo con el esquema para el índice de paquetes.

Este esquema representa la estructura de cada captura indexada,
es decir; es la información que se mostrará al elegir una captuar
para su posterior manipulación.

Clases:
    - CaptureIndex: Clase que representa una captura indexada, que
    muestra información sobre la misma.
    - CaptureIndexResponse: Captura indexada como la devuelve la API.
"""

from datetime import datetime

from pydantic import (
    BaseModel,
    Field
)

from .capture_request import Protocols

class CaptureIndex(BaseModel):
    """
    Esquema que representa una captura indexada.

    Cada captura se indexa, mostrando información sobre la misma:
    - `filename`: Nombre del archivo de la capturar en formato .pcap.
    - `filepath`: Ruta en donde se encuentra el archivo de la captura.
    - `protocol`: Protocolo correspondiente a la captura.
    - `packet_count`: Número de paquetes capturados.
    - `captured_at`: Fecha en la que se realizo la captura (como una
    marca de tiempo completa).    
    """
    filename: str
    filepath: str
    protocol: Protocols
    packet_count: int = Field(ge=1, le=100)
    captured_at: datetime

    model_config = {
        "json_schema_extra": {
            "example": {
                "filename": "captura_tcp_20260805.pcap",
                "filepath": "/data/captures/capture_tcp_20260805.pcap",
                "protocol": "tcp",
                "packet_count": 20,
                "captured_at": "2026-08-05T04:33:42Z",
            }
        }
    }


class CaptureIndexResponse(BaseModel):
    """Captura indexada tal como la devuelve la API.

    Usa `id`, el identificador del documento en MongoDB como texto, y no
    incluye `filepath`: la ruta del archivo solo la necesita el backend.
    Los PCAP derivados (resultado de manipular una captura) traen además
    `source_capture_id` y `modified_packets`; en una captura original son
    `None`. Si se borró la original de una derivada, `source_capture_id`
    es `None` y `source_filename` guarda el nombre de la original.
    """
    id: str
    filename: str
    protocol: Protocols
    packet_count: int
    captured_at: datetime
    source_capture_id: str | None = None
    modified_packets: list[int] | None = None
    source_filename: str | None = None
