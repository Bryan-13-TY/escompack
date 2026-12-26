"""Modelo de una topología ya analizada.

El analizador (:mod:`.parser`) lee el texto. La validación (:mod:`.validator`)
resuelve los nombres y los puertos y arma este modelo. Las configuraciones
(:mod:`.configs`) y la disposición (:mod:`.layout`) lo completan.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from .catalog import DeviceKind, DeviceSpec, PortSpec


class Severity(StrEnum):
    """Gravedad de un problema, igual que en Manipulación.

    - ``error``: impide crear la topología en GNS3.
    - ``warning``: se puede crear, pero algo no va a funcionar como se espera.
    - ``info``: un dato para entender la topología.
    """

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True, slots=True)
class Issue:
    """Un problema del texto.

    :ivar severity: Gravedad.
    :ivar message: Explicación en español, con lo que hay que hacer.
    :ivar line: Línea del texto (desde 1), o ``None`` si es de toda la
        topología.
    """

    severity: Severity
    message: str
    line: int | None = None


@dataclass(frozen=True, slots=True)
class Endpoint:
    """Un extremo de un enlace: equipo y puerto."""

    device: str
    port: str


@dataclass(frozen=True, slots=True)
class Link:
    """Un cable entre dos puertos.

    :ivar a: Primer extremo, como se escribió.
    :ivar b: Segundo extremo.
    :ivar line: Línea donde se declaró.
    """

    a: Endpoint
    b: Endpoint
    line: int


@dataclass(slots=True)
class Interface:
    """Un puerto de un equipo y lo que se le configuró.

    :ivar spec: El puerto del catálogo.
    :ivar link: El enlace conectado, si lo hay.
    :ivar address: IP y máscara, si se le asignó.
    :ivar address_line: Línea de la instrucción ``ip``.
    :ivar igmp_groups: Grupos a los que se une el router en esta interfaz.
    """

    spec: PortSpec
    link: Link | None = None
    address: IPv4Interface | None = None
    address_line: int | None = None
    igmp_groups: list[IPv4Address] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class StaticRoute:
    """Ruta estática de un router: ``ip route``."""

    network: IPv4Network
    next_hop: IPv4Address
    line: int


@dataclass(frozen=True, slots=True)
class MsdpPeer:
    """Par MSDP de un router.

    :ivar peer: Nombre del otro router.
    :ivar address: IP del otro router en la red que comparten.
    :ivar source: Interfaz propia desde la que se abre la sesión TCP.
    """

    peer: str
    address: IPv4Address
    source: PortSpec


@dataclass(slots=True)
class Device:
    """Un equipo declarado.

    :ivar name: Nombre, como se declaró.
    :ivar spec: Su tipo en el catálogo.
    :ivar line: Línea donde se declaró.
    :ivar interfaces: Sus puertos, por nombre corto y en orden.
    :ivar gateway: Puerta de enlace (solo PC).
    :ivar ospf: Si el router corre OSPF.
    :ivar multicast: Si el router enruta multicast (PIM).
    :ivar routes: Rutas estáticas (solo router).
    :ivar msdp_peers: Pares MSDP (solo router).
    :ivar x: Posición horizontal en el lienzo.
    :ivar y: Posición vertical en el lienzo.
    :ivar config: Configuración inicial generada: la de IOS en un router, el
        script de inicio en una PC; ``None`` en switches y hubs, o si la
        topología tiene errores.
    """

    name: str
    spec: DeviceSpec
    line: int
    interfaces: dict[str, Interface]
    gateway: IPv4Address | None = None
    ospf: bool = False
    multicast: bool = False
    routes: list[StaticRoute] = field(default_factory=list)
    msdp_peers: list[MsdpPeer] = field(default_factory=list)
    x: int = 0
    y: int = 0
    config: str | None = None

    @property
    def kind(self) -> DeviceKind:
        """Tipo de equipo."""
        return self.spec.kind

    def addressed(self) -> list[Interface]:
        """Interfaces con IP, en el orden de los puertos."""
        return [iface for iface in self.interfaces.values() if iface.address is not None]


@dataclass(slots=True)
class Segment:
    """Un dominio de difusión: lo que queda unido por cables, switches y hubs.

    :ivar members: Interfaces de routers y PC que comparten el segmento.
    :ivar network: Subred del segmento, la de su primera interfaz con IP.
    """

    members: list[Endpoint]
    network: IPv4Network | None = None


@dataclass(slots=True)
class Topology:
    """La topología resuelta.

    :ivar name: Nombre que se dio con ``topologia``, si se dio.
    :ivar devices: Equipos por nombre, en el orden en que se declararon.
    :ivar links: Enlaces válidos.
    :ivar segments: Segmentos con al menos una interfaz de router o PC.
    """

    name: str | None = None
    devices: dict[str, Device] = field(default_factory=dict)
    links: list[Link] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)


@dataclass(slots=True)
class Analysis:
    """Resultado de analizar un texto.

    :ivar topology: Lo que se pudo resolver.
    :ivar issues: Problemas, ordenados por línea.
    """

    topology: Topology
    issues: list[Issue]

    @property
    def ok(self) -> bool:
        """Si no hay errores: la topología se puede crear en GNS3."""
        return not any(issue.severity is Severity.ERROR for issue in self.issues)
