"""IGMP v1, v2 y v3 (RFC 1112, 2236 y 3376) editado sobre sus bytes.

Un mensaje IGMP viaja directo sobre IPv4 (protocolo 2). El tipo ``0x13``
es DVMRP y lo atiende :mod:`.dvmrp`.
"""

from ipaddress import IPv4Address

from scapy.layers.inet import IP
from scapy.packet import Packet, Raw

from .messages import (
    MessageSpec,
    Section,
    checksum,
    fits,
    hexa,
    ipv4,
    rest_section,
    uint,
)
from .model import Issue, LayerName, Severity

IP_PROTO_IGMP = 2
DVMRP_TYPE = 0x13

TYPES = {
    0x11: "Membership Query",
    0x12: "Membership Report v1",
    0x16: "Membership Report v2",
    0x17: "Leave Group",
    0x22: "Membership Report v3",
}
RECORD_TYPES = {
    1: "MODE_IS_INCLUDE",
    2: "MODE_IS_EXCLUDE",
    3: "CHANGE_TO_INCLUDE_MODE",
    4: "CHANGE_TO_EXCLUDE_MODE",
    5: "ALLOW_NEW_SOURCES",
    6: "BLOCK_OLD_SOURCES",
}
ALL_HOSTS = IPv4Address("224.0.0.1")
ALL_ROUTERS = IPv4Address("224.0.0.2")
IGMPV3_REPORTS = IPv4Address("224.0.0.22")


def locate_igmp(packet: Packet) -> Packet | None:
    """``Raw`` que lleva un IGMP (todo IGMP salvo el tipo DVMRP)."""
    layer = _ip_raw(packet)
    if layer is None or layer.load[0] == DVMRP_TYPE:
        return None
    return layer


def _ip_raw(packet: Packet) -> Packet | None:
    """``Raw`` directamente bajo un IPv4 con protocolo IGMP y datos."""
    ip = packet.getlayer(IP)
    if ip is None or ip.proto != IP_PROTO_IGMP or ip.frag:
        return None
    payload = ip.payload
    if type(payload) is not Raw or not payload.load:
        return None
    return payload


def parse(data: bytes) -> list[Section]:
    """Describe un mensaje IGMP como secciones."""
    if len(data) < 4:
        return rest_section("igmp", "IGMP (incompleto)", data, 0)
    kind = data[0]
    if kind == 0x22:
        return _parse_report_v3(data)
    return _parse_basic(data, kind)


def _parse_basic(data: bytes, kind: int) -> list[Section]:
    slots = [
        uint("type", "Tipo", 0, 1, names=TYPES),
        uint("max_resp", "Tiempo máx. de respuesta (1/10 s)", 1, 1),
        checksum(2),
    ]
    end = 4
    if fits(data, 4, 4):
        slots.append(ipv4("group", "Dirección de grupo", 4))
        end = 8
    sections = []
    query_v3 = kind == 0x11 and len(data) >= 12
    if query_v3:
        slots += [
            uint("resv", "Reservado", 8, 1, mask=0xF0),
            uint("s", "Suprimir procesamiento del router (S)", 8, 1, mask=0x08),
            uint("qrv", "QRV", 8, 1, mask=0x07),
            uint("qqic", "QQIC", 9, 1),
            uint("nsrc", "Número de fuentes", 10, 2),
        ]
        end = 12
    sections.append(Section("igmp", "IGMP", 0, end, tuple(slots)))
    if query_v3:
        sources = [
            ipv4(f"src{i}", f"Fuente {i + 1}", end + 4 * i)
            for i in range(int.from_bytes(data[10:12], "big"))
            if fits(data, end + 4 * i, 4)
        ]
        if sources:
            sections.append(
                Section("igmp_sources", "Fuentes", end, 4 * len(sources), tuple(sources))
            )
        end += 4 * len(sources)
    return sections + rest_section("igmp_data", "Datos adicionales", data, end)


def _parse_report_v3(data: bytes) -> list[Section]:
    head = [
        uint("type", "Tipo", 0, 1, names=TYPES),
        uint("resv1", "Reservado", 1, 1),
        checksum(2),
    ]
    if not fits(data, 4, 4):
        return [Section("igmp", "IGMP", 0, len(data), tuple(head))]
    head += [
        uint("resv2", "Reservado", 4, 2),
        uint("nrec", "Número de registros", 6, 2),
    ]
    sections = [Section("igmp", "IGMP", 0, 8, tuple(head))]
    offset = 8
    for i in range(int.from_bytes(data[6:8], "big")):
        if not fits(data, offset, 8):
            break
        nsrc = int.from_bytes(data[offset + 2 : offset + 4], "big")
        aux = data[offset + 1] * 4
        slots = [
            uint("rtype", "Tipo de registro", offset, 1, names=RECORD_TYPES),
            uint("auxlen", "Longitud de datos aux. (palabras)", offset + 1, 1),
            uint("nsrc", "Número de fuentes", offset + 2, 2),
            ipv4("group", "Dirección de grupo", offset + 4),
        ]
        cursor = offset + 8
        for j in range(nsrc):
            if not fits(data, cursor, 4):
                break
            slots.append(ipv4(f"src{j}", f"Fuente {j + 1}", cursor))
            cursor += 4
        size = min(aux, len(data) - cursor)
        if size > 0:
            slots.append(hexa("aux", "Datos auxiliares", cursor, size))
            cursor += size
        sections.append(
            Section(f"igmp_rec{i}", f"Registro de grupo {i + 1}", offset,
                    cursor - offset, tuple(slots))
        )
        offset = cursor
    return sections + rest_section("igmp_data", "Datos adicionales", data, offset)


# --- Reglas ----------------------------------------------------------------

def _issue(code: str, message: str, header: str, field: str | None = None) -> Issue:
    return Issue(severity=Severity.WARNING, code=code, message=message,
                 header=header, field=field)


def rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    """Coherencia del mensaje IGMP consigo mismo y con la cabecera IP."""
    if len(data) < 4:
        return [_issue("igmp_truncated", "El mensaje IGMP tiene menos de 4 bytes.",
                       "igmp")]
    ip = packet[IP]
    kind = data[0]
    issues: list[Issue] = []
    if kind not in TYPES:
        issues.append(_issue("igmp_unknown_type",
                             f"El tipo IGMP 0x{kind:02x} no está asignado.",
                             "igmp", "type"))
        return issues
    if ip.ttl != 1:
        issues.append(_issue("igmp_ttl_not_one",
                             "IGMP se envía siempre con TTL 1.", "ipv4", "ttl"))
    if kind != 0x22 and len(data) >= 8:
        group = IPv4Address(bytes(data[4:8]))
        issues += _group_rules(kind, group, IPv4Address(ip.dst), len(data))
    elif kind == 0x22:
        if IPv4Address(ip.dst) != IGMPV3_REPORTS:
            issues.append(_issue("igmp_dst_mismatch",
                                 "Un Report v3 se envía a 224.0.0.22.", "ipv4", "dst"))
    return issues


def _group_rules(
    kind: int, group: IPv4Address, dst: IPv4Address, length: int
) -> list[Issue]:
    issues: list[Issue] = []
    if kind == 0x11:
        if int(group) == 0 and dst != ALL_HOSTS:
            issues.append(_issue("igmp_dst_mismatch",
                                 "Una consulta general se envía a 224.0.0.1.",
                                 "ipv4", "dst"))
        elif int(group) != 0 and not group.is_multicast:
            issues.append(_issue("igmp_group_not_multicast",
                                 "La dirección de grupo no es multicast.",
                                 "igmp", "group"))
        if length != 8 and length < 12:
            issues.append(_issue("igmp_length",
                                 "Una consulta mide 8 bytes (v1/v2) o 12 o más (v3).",
                                 "igmp"))
        return issues
    if not group.is_multicast:
        issues.append(_issue("igmp_group_not_multicast",
                             "La dirección de grupo no es multicast.",
                             "igmp", "group"))
    expected = ALL_ROUTERS if kind == 0x17 else group
    if dst != expected:
        issues.append(_issue("igmp_dst_mismatch",
                             f"Este mensaje se envía a {expected}.", "ipv4", "dst"))
    if length != 8:
        issues.append(_issue("igmp_length",
                             "Este mensaje IGMP mide 8 bytes.", "igmp"))
    return issues


IGMP = MessageSpec(
    key="igmp",
    label="IGMP",
    layer=LayerName.INTERNET,
    locate=locate_igmp,
    parse=parse,
    rules=(rules,),
    checksum_section="igmp",
)
