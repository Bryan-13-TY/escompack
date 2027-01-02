"""Entrada y salida de la API del constructor de topologías."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field

from app.services.topology_builder import CATALOG, Analysis, DeviceKind, Severity
from app.services.topology_builder.model import Device, Endpoint, Interface

#: Tope del texto: sobra para 40 equipos con sus enlaces y direcciones.
MAX_TEXT_LENGTH = 20_000
#: Tope de equipos con posición fija (los que admite una topología, con holgura).
MAX_POSITIONS = 100
#: Tope de una coordenada, en píxeles de GNS3 (el lienzo es mucho menor).
MAX_COORDINATE = 20_000


class Point(BaseModel):
    """Posición de un equipo en el lienzo (píxeles de GNS3, origen al centro)."""

    x: int = Field(ge=-MAX_COORDINATE, le=MAX_COORDINATE)
    y: int = Field(ge=-MAX_COORDINATE, le=MAX_COORDINATE)


Positions = Annotated[dict[str, Point], Field(max_length=MAX_POSITIONS)]


def as_tuples(positions: dict[str, Point]) -> dict[str, tuple[int, int]]:
    """Las posiciones como pares ``(x, y)``, como las recibe ``analyze``."""
    return {name: (point.x, point.y) for name, point in positions.items()}


class BuilderRequest(BaseModel):
    """Texto de una topología.

    :ivar text: Lo que escribió el alumno en el lenguaje de topologías.
    :ivar positions: Equipos que acomodó a mano en el diagrama, por nombre;
        no se mueven (los nombres que no existen se ignoran).
    """

    text: str = Field(max_length=MAX_TEXT_LENGTH)
    positions: Positions = {}


class IssueOut(BaseModel):
    """Un problema del texto, con su línea (desde 1) o ``None`` si es general."""

    severity: Severity
    message: str
    line: int | None


class EndpointOut(BaseModel):
    """Equipo y puerto (nombre corto)."""

    device: str
    port: str

    @classmethod
    def of(cls, end: Endpoint) -> "EndpointOut":
        return cls(device=end.device, port=end.port)


class InterfaceOut(BaseModel):
    """Un puerto y lo que tiene configurado.

    :ivar port: Nombre corto (``f0/0``).
    :ivar long_name: Nombre completo (``FastEthernet0/0``).
    :ivar linked: Si tiene un cable.
    :ivar address: IP con prefijo, o ``None``.
    :ivar igmp_groups: Grupos a los que se une (solo router).
    """

    port: str
    long_name: str
    linked: bool
    address: str | None
    igmp_groups: list[str]

    @classmethod
    def of(cls, iface: Interface) -> "InterfaceOut":
        return cls(
            port=iface.spec.name,
            long_name=iface.spec.long_name,
            linked=iface.link is not None,
            address=str(iface.address) if iface.address else None,
            igmp_groups=[str(group) for group in iface.igmp_groups],
        )


class DeviceOut(BaseModel):
    """Un equipo con su posición y su configuración generada.

    :ivar kind: ``router``, ``switch``, ``hub`` o ``pc``.
    :ivar template: Plantilla de GNS3 de la que se creará.
    :ivar line: Línea donde se declaró.
    :ivar x: Posición horizontal (píxeles de GNS3, origen al centro).
    :ivar y: Posición vertical.
    :ivar config: *startup-config* de IOS o script de VPCS; ``None`` en
        switches y hubs, o si hay errores.
    """

    name: str
    kind: DeviceKind
    template: str
    line: int
    x: int
    y: int
    interfaces: list[InterfaceOut]
    gateway: str | None
    ospf: bool
    multicast: bool
    config: str | None

    @classmethod
    def of(cls, device: Device) -> "DeviceOut":
        return cls(
            name=device.name,
            kind=device.kind,
            template=device.spec.template,
            line=device.line,
            x=device.x,
            y=device.y,
            interfaces=[InterfaceOut.of(iface) for iface in device.interfaces.values()],
            gateway=str(device.gateway) if device.gateway else None,
            ospf=device.ospf,
            multicast=device.multicast,
            config=device.config,
        )


class LinkOut(BaseModel):
    """Un cable y la línea donde se declaró."""

    a: EndpointOut
    b: EndpointOut
    line: int


class SegmentOut(BaseModel):
    """Un dominio de difusión: su red (si ya tiene IP) y sus interfaces."""

    network: str | None
    members: list[EndpointOut]


class AnalysisOut(BaseModel):
    """Resultado de analizar un texto.

    :ivar name: Nombre que se dio con ``topologia``.
    :ivar ok: Si no hay errores (se puede crear en GNS3).
    :ivar issues: Problemas, por línea.
    :ivar devices: Equipos, en el orden en que se declararon.
    :ivar links: Enlaces válidos.
    :ivar segments: Dominios de difusión.
    """

    name: str | None
    ok: bool
    issues: list[IssueOut]
    devices: list[DeviceOut]
    links: list[LinkOut]
    segments: list[SegmentOut]

    @classmethod
    def of(cls, analysis: Analysis) -> "AnalysisOut":
        topology = analysis.topology
        return cls(
            name=topology.name,
            ok=analysis.ok,
            issues=[
                IssueOut(severity=issue.severity, message=issue.message, line=issue.line)
                for issue in analysis.issues
            ],
            devices=[DeviceOut.of(device) for device in topology.devices.values()],
            links=[
                LinkOut(a=EndpointOut.of(link.a), b=EndpointOut.of(link.b), line=link.line)
                for link in topology.links
            ],
            segments=[
                SegmentOut(
                    network=str(segment.network) if segment.network else None,
                    members=[EndpointOut.of(end) for end in segment.members],
                )
                for segment in topology.segments
            ],
        )


class CatalogDeviceOut(BaseModel):
    """Un tipo de equipo que se puede declarar.

    :ivar kind: Palabra clave.
    :ivar label: Nombre legible.
    :ivar template: Plantilla de GNS3.
    :ivar ports: Nombres cortos de sus puertos.
    """

    kind: DeviceKind
    label: str
    template: str
    ports: list[str]


class CatalogOut(BaseModel):
    """Lo que el lenguaje admite: equipos y límites."""

    devices: list[CatalogDeviceOut]
    max_routers: int

    @classmethod
    def build(cls, max_routers: int) -> "CatalogOut":
        return cls(
            devices=[
                CatalogDeviceOut(
                    kind=spec.kind,
                    label=spec.label,
                    template=spec.template,
                    ports=[port.name for port in spec.ports],
                )
                for spec in CATALOG.values()
            ],
            max_routers=max_routers,
        )


class DeployState(StrEnum):
    """Etapas de un despliegue en GNS3.

    ``creating`` (proyecto, nodos, configuraciones y enlaces) → ``starting``
    (arrancar los nodos) → ``finished``, ``failed`` o ``cancelled``. Si falla
    o se cancela, el proyecto que se creó se borra.
    """

    CREATING = "creating"
    STARTING = "starting"
    FINISHED = "finished"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_final(self) -> bool:
        """Si el despliegue ya terminó (bien, mal o cancelado)."""
        return self in {DeployState.FINISHED, DeployState.FAILED, DeployState.CANCELLED}


class DeployRequest(BaseModel):
    """Pedido de crear una topología en GNS3.

    :ivar text: El texto de la topología; se vuelve a analizar en el
        servidor, así que debe estar libre de errores.
    :ivar start_nodes: Si se arrancan los nodos al terminar.
    :ivar positions: Equipos acomodados a mano, como en :class:`BuilderRequest`.
    """

    text: str = Field(max_length=MAX_TEXT_LENGTH)
    start_nodes: bool = True
    positions: Positions = {}


class DeployJobInfo(BaseModel):
    """Estado de un despliegue.

    :ivar job_id: Identificador del despliegue.
    :ivar project_name: Nombre del proyecto en GNS3 (único).
    :ivar project_id: Identificador del proyecto, en cuanto existe.
    :ivar state: Etapa en que va.
    :ivar step: Qué está haciendo, para mostrarlo («Creando R1…»).
    :ivar done: Pasos terminados.
    :ivar total: Pasos en total (nodos, configuraciones, enlaces y arranque).
    :ivar error: Motivo, si falló.
    :ivar warning: Aviso que no impidió terminar (p. ej. no se pudo borrar
        el proyecto tras un fallo).
    :ivar created_at: Cuándo se pidió.
    :ivar finished_at: Cuándo terminó, o ``None`` si sigue.
    """

    job_id: str
    project_name: str
    project_id: str | None
    state: DeployState
    step: str
    done: int
    total: int
    error: str | None
    warning: str | None
    created_at: datetime
    finished_at: datetime | None


class RouterImageOut(BaseModel):
    """Imagen del c7200 que se puede descargar.

    :ivar filename: Nombre del archivo.
    :ivar size: Tamaño en bytes.
    """

    filename: str
    size: int


class RequirementsOut(BaseModel):
    """Lo que necesita GNS3 para crear las topologías, y cómo conseguirlo.

    :ivar missing_templates: Plantillas del catálogo que GNS3 no tiene
        (p. ej. ``["c7200"]``); ``None`` si GNS3 no respondió y no se sabe.
    :ivar router_image: Imagen del c7200 de esta instalación, o ``None``.
    """

    missing_templates: list[str] | None
    router_image: RouterImageOut | None
