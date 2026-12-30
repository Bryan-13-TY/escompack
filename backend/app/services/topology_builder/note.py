"""Nota con las direcciones IP de la topología, para el lienzo de GNS3.

GNS3 guarda una nota de su barra de herramientas (*Add note*) como un
*drawing*: un SVG con un solo elemento ``<text>`` cuyo contenido conserva los
saltos de línea. Aquí se arma ese SVG con las interfaces con IP agrupadas
por red (con la puerta de enlace de las PC), en columnas alineadas, y se
coloca a la derecha del dibujo que calculó :mod:`.layout`, a la altura del
equipo más alto.
"""

from dataclasses import dataclass
from ipaddress import IPv4Network
from xml.sax.saxutils import escape

from .model import Topology

TITLE = "Direcciones IP"
#: Sangría de las interfaces bajo su red.
INDENT = "  "
#: Fuente y estilo de las notas que crea GNS3 por defecto.
FONT_FAMILY = "TypeWriter"
FONT_SIZE = 10
#: Ancho aproximado de un carácter y alto de una línea, en píxeles, para el
#: tamaño del SVG (la interfaz de GNS3 lo usa como caja del texto).
CHAR_WIDTH = 8
LINE_HEIGHT = 16
#: Separación entre el equipo más a la derecha y la nota. La posición de un
#: nodo es su esquina superior izquierda y sus iconos miden unos 65 px.
GAP = 130


@dataclass(frozen=True, slots=True)
class Note:
    """Una nota lista para ``POST /projects/{id}/drawings``.

    :ivar svg: El SVG con el texto.
    :ivar x: Posición horizontal (esquina superior izquierda).
    :ivar y: Posición vertical.
    """

    svg: str
    x: int
    y: int


def address_lines(topology: Topology) -> list[str]:
    """Las direcciones agrupadas por red, con columnas alineadas.

    Cada red (la de cada interfaz, ``IPv4Interface.network``) va tras una
    línea vacía, que la separa del título y de la red anterior, y abre con
    ``Red 192.168.1.0/24`` y debajo, con sangría, una línea por interfaz:
    equipo, puerto e IP (sin prefijo: ya lo dice la red). Una PC con puerta
    de enlace la agrega como ``gw 192.168.1.254``. Las redes van en el orden
    en que aparecen al recorrer los equipos como se declararon y sus
    puertos en el orden del catálogo; dentro de una red, en ese mismo orden.
    Las columnas se alinean en toda la nota, no solo dentro de cada red.

    :param topology: Topología ya validada.
    :returns: Las líneas sin el título; vacía si nadie tiene IP.
    """
    groups: dict[IPv4Network, list[tuple[str, str, str, str]]] = {}
    for device in topology.devices.values():
        gateway = f"gw {device.gateway}" if device.gateway is not None else ""
        for name, iface in device.interfaces.items():
            if iface.address is None:
                continue
            row = (device.name, name, str(iface.address.ip), gateway)
            groups.setdefault(iface.address.network, []).append(row)
    rows = [row for members in groups.values() for row in members]
    if not rows:
        return []
    widths = [max(len(row[column]) for row in rows) for column in range(3)]
    lines = []
    for network, members in groups.items():
        lines += ["", f"Red {network}"]  # línea vacía: separa del título y de la red anterior
        for row in members:
            cells = [cell.ljust(width) for cell, width in zip(row, widths)] + [row[3]]
            lines.append((INDENT + "  ".join(cells)).rstrip())
    return lines


def address_note(topology: Topology) -> Note | None:
    """La nota de direcciones de la topología, o ``None`` si nadie tiene IP.

    :param topology: Topología ya validada y acomodada (con ``x`` e ``y``).
    """
    lines = address_lines(topology)
    if not lines:
        return None
    text = "\n".join([TITLE, *lines])
    width = CHAR_WIDTH * max(len(line) for line in lines + [TITLE])
    height = LINE_HEIGHT * (len(lines) + 1)
    svg = (
        f'<svg width="{width}" height="{height}">'
        f'<text font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}.0" font-weight="bold" '
        f'fill="#000000" fill-opacity="1.0">{escape(text)}</text></svg>'
    )
    devices = topology.devices.values()
    return Note(
        svg=svg,
        x=max(device.x for device in devices) + GAP,
        y=min(device.y for device in devices),
    )
