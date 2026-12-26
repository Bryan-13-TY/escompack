"""Catálogo de equipos que el constructor de topologías puede crear.

Se limita a lo que está instalado en GNS3: el router ``c7200`` (IOS 12.4)
y los equipos integrados *Ethernet switch*, *Ethernet hub* y *VPCS*. Cada
puerto lleva el número de adaptador y de puerto con que GNS3 lo identifica
en un enlace, y los nombres con que lo escribe el alumno.

Para agregar un equipo basta con describirlo aquí: el analizador, la
validación y el despliegue leen este catálogo.
"""

import re
from dataclasses import dataclass
from enum import StrEnum


class DeviceKind(StrEnum):
    """Tipos de equipo del lenguaje; cada uno es una palabra clave."""

    ROUTER = "router"
    SWITCH = "switch"
    HUB = "hub"
    PC = "pc"


@dataclass(frozen=True, slots=True)
class PortSpec:
    """Un puerto Ethernet de un equipo.

    :ivar name: Nombre corto, como se muestra (``f0/0``, ``e3``).
    :ivar long_name: Nombre completo, como lo escribe IOS o GNS3
        (``FastEthernet0/0``, ``Ethernet3``).
    :ivar adapter: Adaptador en GNS3.
    :ivar port: Puerto dentro del adaptador en GNS3.
    """

    name: str
    long_name: str
    adapter: int
    port: int


@dataclass(frozen=True, slots=True)
class DeviceSpec:
    """Un tipo de equipo y sus puertos.

    :ivar kind: Palabra clave del lenguaje.
    :ivar template: Nombre de la plantilla de GNS3 de la que se crea.
    :ivar label: Nombre legible, para los mensajes.
    :ivar ports: Puertos, en el orden en que se asignan si el alumno no
        escribe uno.
    :ivar port_pattern: Expresión regular que reconoce cómo se escribe un
        puerto; sus grupos son los números del puerto.
    :ivar routes: Si trabaja en la capa de red (lleva IP por interfaz y
        enruta) en lugar de solo reenviar tramas.
    """

    kind: DeviceKind
    template: str
    label: str
    ports: tuple[PortSpec, ...]
    port_pattern: re.Pattern[str]
    routes: bool = False

    @property
    def is_layer2(self) -> bool:
        """Si solo reenvía tramas (switch o hub): no lleva IP."""
        return self.kind in (DeviceKind.SWITCH, DeviceKind.HUB)

    def find_port(self, text: str) -> PortSpec | None:
        """Busca el puerto que el alumno escribió, sin importar mayúsculas.

        Acepta las formas corta y larga: ``f0/0``, ``fa0/0`` y
        ``FastEthernet0/0`` en el router; ``e0``, ``eth0`` y ``Ethernet0``
        en los demás.

        :param text: El puerto tal como se escribió.
        :returns: El puerto, o ``None`` si el equipo no lo tiene.
        """
        match = self.port_pattern.fullmatch(text.strip())
        if match is None:
            return None
        wanted = "/".join(str(int(group)) for group in match.groups())
        # El nombre corto es una letra seguida de los números: «f1/0», «e3».
        return next((port for port in self.ports if port.name[1:] == wanted), None)

    def port_names(self) -> str:
        """Los puertos del equipo para un mensaje: ``f0/0, f1/0…``."""
        return ", ".join(port.name for port in self.ports)


def _ethernet_ports(count: int) -> tuple[PortSpec, ...]:
    return tuple(PortSpec(f"e{n}", f"Ethernet{n}", 0, n) for n in range(count))


_ETHERNET_PATTERN = re.compile(r"(?:e|eth|ethernet)(\d+)", re.IGNORECASE)

#: El c7200 instalado lleva C7200-IO-FE en la ranura 0 (una FastEthernet) y
#: PA-2FE-TX en las ranuras 1 y 2 (dos cada una).
_C7200_PORTS = tuple(
    PortSpec(f"f{slot}/{port}", f"FastEthernet{slot}/{port}", slot, port)
    for slot, count in ((0, 1), (1, 2), (2, 2))
    for port in range(count)
)

CATALOG: dict[DeviceKind, DeviceSpec] = {
    DeviceKind.ROUTER: DeviceSpec(
        kind=DeviceKind.ROUTER,
        template="c7200",
        label="router c7200",
        ports=_C7200_PORTS,
        port_pattern=re.compile(r"(?:f|fa|fastethernet)(\d+)/(\d+)", re.IGNORECASE),
        routes=True,
    ),
    DeviceKind.SWITCH: DeviceSpec(
        kind=DeviceKind.SWITCH,
        template="Ethernet switch",
        label="switch",
        ports=_ethernet_ports(8),
        port_pattern=_ETHERNET_PATTERN,
    ),
    DeviceKind.HUB: DeviceSpec(
        kind=DeviceKind.HUB,
        template="Ethernet hub",
        label="hub",
        ports=_ethernet_ports(8),
        port_pattern=_ETHERNET_PATTERN,
    ),
    DeviceKind.PC: DeviceSpec(
        kind=DeviceKind.PC,
        template="VPCS",
        label="PC (VPCS)",
        ports=_ethernet_ports(1),
        port_pattern=_ETHERNET_PATTERN,
    ),
}
