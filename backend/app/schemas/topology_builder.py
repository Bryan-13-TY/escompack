"""Entrada y salida de la API del constructor de topologías."""

from pydantic import BaseModel, Field

from app.services.topology_builder import CATALOG, Analysis, DeviceKind, Severity
from app.services.topology_builder.model import Device, Endpoint, Interface

#: Tope del texto: sobra para 40 equipos con sus enlaces y direcciones.
MAX_TEXT_LENGTH = 20_000


class BuilderRequest(BaseModel):
    """Texto de una topología.

    :ivar text: Lo que escribió el alumno en el lenguaje de topologías.
    """

    text: str = Field(max_length=MAX_TEXT_LENGTH)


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
