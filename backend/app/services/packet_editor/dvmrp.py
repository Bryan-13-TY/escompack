"""DVMRP (RFC 1075 y borrador v3) editado sobre sus bytes.

DVMRP viaja como IGMP de tipo ``0x13`` (protocolo IP 2). Se interpretan
a fondo los mensajes que genera ``mrinfo``: *Ask Neighbors 2* (código 5)
y *Neighbors 2* (código 6). El resto de los códigos se muestra como
bytes.

Formato observado en capturas reales de Cisco IOS 12.4::

    13 06 77 9f | 00 4a 04 0c | 0a 00 0c 02 01 00 44 01 0a 00 0c 01
    tipo código  reservado,      IP local, métrica, umbral, banderas,
          checksum capacidades,  n.º de vecinos, vecinos
                  versión menor,
                  versión mayor
"""

from ipaddress import IPv4Address

from scapy.layers.inet import IP
from scapy.packet import Packet

from .igmp import DVMRP_TYPE, _ip_raw
from .messages import (
    MessageSpec,
    Section,
    Slot,
    checksum,
    fits,
    hexa,
    ipv4,
    rest_section,
    uint,
)
from .model import FieldKind, Issue, LayerName, Severity

CODES = {
    1: "Probe",
    2: "Report",
    3: "Ask Neighbors",
    4: "Neighbors",
    5: "Ask Neighbors 2",
    6: "Neighbors 2",
    7: "Prune",
    8: "Graft",
    9: "Graft Ack",
}
# Bits de capacidades (por convención de mrouted). Los tres que usa
# Cisco IOS (P, M y A) se confirmaron al comparar los bytes capturados con
# la salida de ``mrinfo`` («flags: PMA» ⇔ 0x4a); el resto no se observó.
CAPABILITIES = {
    "LEAF": 0x01, "PRUNE": 0x02, "GENID": 0x04, "MTRACE": 0x08,
    "SNMP": 0x10, "NETMASK": 0x20, "A": 0x40,
}
# Banderas de interfaz; PIM y QUERIER se confirmaron con «pim/querier».
INTERFACE_FLAGS = {
    "TUNNEL": 0x01, "SRCRT": 0x02, "PIM": 0x04, "DOWN": 0x10,
    "DISABLED": 0x20, "QUERIER": 0x40, "LEAF": 0x80,
}
PROBE_REPORT_GROUP = IPv4Address("224.0.1.4")
INTERFACE_HEADER = 8  # IP local, métrica, umbral, banderas y n.º de vecinos


def locate_dvmrp(packet: Packet) -> Packet | None:
    """``Raw`` que lleva un mensaje IGMP de tipo DVMRP."""
    layer = _ip_raw(packet)
    if layer is None or layer.load[0] != DVMRP_TYPE:
        return None
    return layer


def parse(data: bytes) -> list[Section]:
    """Describe un mensaje DVMRP como secciones."""
    head = [
        uint("type", "Tipo (IGMP)", 0, 1),
        uint("code", "Código DVMRP", 1, 1, names=CODES),
        checksum(2),
    ]
    if len(data) < 4:
        return [Section("dvmrp", "DVMRP", 0, len(data), tuple(head[: len(data)]))]
    code = data[1]
    if code in (5, 6) and fits(data, 4, 4):
        head += [
            uint("reserved", "Reservado", 4, 1),
            Slot("capabilities", "Capacidades", FieldKind.FLAGS, 5, 1,
                 flag_bits=CAPABILITIES),
            uint("minor", "Versión menor", 6, 1),
            uint("major", "Versión mayor", 7, 1),
        ]
        end = 8
    elif fits(data, 4, 4):
        head.append(hexa("word", "Bytes 4-7 (hex)", 4, 4))
        end = 8
    else:
        end = 4
    sections = [Section("dvmrp", "DVMRP", 0, end, tuple(head))]
    if code == 6:
        blocks, end = _parse_interfaces(data, end)
        sections += blocks
    return sections + rest_section("dvmrp_data", "Datos sin interpretar", data, end)


def _parse_interfaces(data: bytes, offset: int) -> tuple[list[Section], int]:
    """Bloques de interfaz de un *Neighbors 2* y la posición donde terminan."""
    sections: list[Section] = []
    index = 0
    while fits(data, offset, INTERFACE_HEADER):
        count = data[offset + 7]
        slots = [
            ipv4("local", "IP local de la interfaz", offset),
            uint("metric", "Métrica", offset + 4, 1),
            uint("threshold", "Umbral TTL", offset + 5, 1),
            Slot("flags", "Banderas de interfaz", FieldKind.FLAGS, offset + 6, 1,
                 flag_bits=INTERFACE_FLAGS),
            uint("count", "Número de vecinos", offset + 7, 1),
        ]
        cursor = offset + INTERFACE_HEADER
        for n in range(count):
            if not fits(data, cursor, 4):
                break
            slots.append(ipv4(f"nbr{n}", f"Vecino {n + 1}", cursor))
            cursor += 4
        sections.append(
            Section(f"dvmrp_if{index}", f"Interfaz {index + 1}", offset,
                    cursor - offset, tuple(slots))
        )
        offset, index = cursor, index + 1
    return sections, offset


# --- Reglas ----------------------------------------------------------------

def _warn(code: str, message: str, header: str, field: str | None = None) -> Issue:
    return Issue(severity=Severity.WARNING, code=code, message=message,
                 header=header, field=field)


def rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    """Coherencia del mensaje DVMRP consigo mismo y con la cabecera IP."""
    if len(data) < 8:
        return [_warn("dvmrp_truncated",
                      "Un mensaje DVMRP mide al menos 8 bytes.", "dvmrp")]
    ip = packet[IP]
    code = data[1]
    issues: list[Issue] = []
    if code not in CODES:
        issues.append(_warn("dvmrp_unknown_code",
                            f"El código DVMRP {code} no está asignado.",
                            "dvmrp", "code"))
    if code in (1, 2) and IPv4Address(ip.dst) != PROBE_REPORT_GROUP:
        issues.append(_warn("dvmrp_dst_mismatch",
                            "Probe y Report se envían a 224.0.1.4.", "ipv4", "dst"))
    if code in (5, 6):
        if IPv4Address(ip.dst).is_multicast:
            issues.append(_warn("dvmrp_dst_multicast",
                                "Ask Neighbors 2 y Neighbors 2 son unicast.",
                                "ipv4", "dst"))
    if code == 5 and len(data) > 8:
        issues.append(_warn("dvmrp_ask_has_body",
                            "Ask Neighbors 2 no lleva datos después del "
                            "encabezado.", "dvmrp"))
    if code == 6:
        issues += _interface_rules(sections, data)
    return issues


def _interface_rules(sections: list[Section], data: bytes) -> list[Issue]:
    issues: list[Issue] = []
    for section in sections:
        if not section.key.startswith("dvmrp_if"):
            continue
        count = section.slot("count")
        declared = int(count.read_int(data)) if count else 0
        present = sum(1 for s in section.slots if s.key.startswith("nbr"))
        if declared != present:
            issues.append(_warn(
                "dvmrp_neighbors_truncated",
                f"{section.label} declara {declared} vecinos pero el mensaje "
                f"solo trae {present}.", section.key, "count"))
    if any(s.key == "dvmrp_data" for s in sections):
        issues.append(_warn("dvmrp_trailing_data",
                            "Sobran bytes después del último bloque de interfaz.",
                            "dvmrp_data"))
    return issues


DVMRP = MessageSpec(
    key="dvmrp",
    label="DVMRP",
    layer=LayerName.INTERNET,
    locate=locate_dvmrp,
    parse=parse,
    rules=(rules,),
    checksum_section="dvmrp",
)
