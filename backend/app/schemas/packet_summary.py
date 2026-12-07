"""Esquema del resumen de un paquete capturado."""

from pydantic import(
    BaseModel,
    ConfigDict,
    Field,
)


class PacketSummary(BaseModel):
    """Fila que la interfaz muestra por cada paquete capturado.
    
    Attributes:
        number: Posición del paquete en la captura, desde 1.
        source: Dirección de origen, o `None` si no se puede determinar.
        destination: Dirección de destino, o `None` si no se determina.
        protocol: Protocolo indentificaso del paquete.
        length: Longitud original de la trama, en bytes.
        summary: Descripción breve generada por Scapy.
    """

    model_config = ConfigDict(frozen=True)

    number: int = Field(ge=1)
    source: str | None
    destination: str | None
    protocol: str
    length: int = Field(ge=0)
    summary: str
