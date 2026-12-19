"""MSDP (RFC 3618): mensajes TLV sobre TCP, puerto 639.

Cada mensaje es un TLV: tipo (1 byte), longitud (2 bytes, **incluye** los
3 de la cabecera) y valor. Un segmento TCP puede llevar varios. Se
interpretan Keepalive, Source-Active y Notification; el resto de los
tipos se muestra como bytes.

No se reensambla el flujo TCP: un TLV partido entre dos segmentos se
muestra truncado y se advierte.
"""

import re
from ipaddress import IPv4Address

from scapy.layers.inet import TCP
from scapy.packet import Packet, Raw

from .messages import MessageSpec, Section, fits, hexa, ipv4, uint
from .model import Issue, LayerName, Severity

PORT = 639
_TLV_KEY = re.compile(r"^msdp_tlv\d+$")
TLV_HEADER = 3
TYPES = {
    1: "Source-Active", 2: "Source-Active Request", 3: "Source-Active Response",
    4: "Keepalive", 5: "Notification", 6: "Traceroute in Progress",
    7: "Traceroute Reply",
}
SA_ENTRY = 12  # reservado (3), longitud del prefijo (1), grupo (4), fuente (4)
SA_HEADER = 8  # cabecera TLV (3), n.º de entradas (1) y dirección del RP (4)


def locate_msdp(packet: Packet) -> Packet | None:
    """``Raw`` que lleva TLVs de MSDP (segmento TCP del puerto 639 con datos)."""
    tcp = packet.getlayer(TCP)
    if tcp is None or PORT not in (tcp.sport, tcp.dport):
        return None
    payload = tcp.payload
    if type(payload) is not Raw or not payload.load:
        return None
    return payload


def parse(data: bytes) -> list[Section]:
    """Describe cada TLV del segmento como una sección."""
    sections: list[Section] = []
    offset, index = 0, 0
    while fits(data, offset, TLV_HEADER):
        length = int.from_bytes(data[offset + 1 : offset + 3], "big")
        end = min(max(length, TLV_HEADER) + offset, len(data))
        key = f"msdp_tlv{index}"
        slots = [
            uint("type", "Tipo", offset, 1, names=TYPES),
            uint("length", "Longitud (incluye la cabecera)", offset + 1, 2),
        ]
        entries = _body(data[:end], data[offset], offset, key, slots)
        sections.append(Section(key, f"TLV {index + 1}", offset, end - offset,
                                tuple(slots)))
        sections += entries
        offset, index = end, index + 1
    if offset < len(data):
        sections.append(Section(
            "msdp_data", "Bytes sin interpretar", offset, len(data) - offset,
            (hexa("data", "Datos (hex)", offset, len(data) - offset,
                  variable=True),)))
    return sections


def _body(data: bytes, kind: int, start: int, key: str, slots: list) -> list[Section]:
    """Agrega a ``slots`` el valor del TLV; devuelve las secciones de entradas SA."""
    at = start + TLV_HEADER
    if kind == 1 and fits(data, at, 5):
        slots += [
            uint("count", "Número de entradas", at, 1),
            ipv4("rp", "Dirección del RP", at + 1),
        ]
        return _sa_entries(data, at + 5, key, data[at])
    if kind == 5 and fits(data, at, 2):
        slots += [
            uint("o_bit", "Bit O", at, 1, mask=0x80),
            uint("error", "Código de error", at, 1, mask=0x7F),
            uint("subcode", "Subcódigo", at + 1, 1),
        ]
        at += 2
    if at < len(data):
        label = "Datos" if kind == 1 else "Valor (hex)"
        slots.append(hexa("value", label, at, len(data) - at))
    return []


def _sa_entries(data: bytes, offset: int, key: str, count: int) -> list[Section]:
    sections: list[Section] = []
    for n in range(count):
        if not fits(data, offset, SA_ENTRY):
            break
        sections.append(Section(
            f"{key}_e{n}", f"Entrada SA {n + 1}", offset, SA_ENTRY, (
                uint("reserved", "Reservado", offset, 3),
                uint("prefix", "Longitud del prefijo de la fuente", offset + 3, 1),
                ipv4("group", "Dirección de grupo", offset + 4),
                ipv4("source", "Dirección de la fuente", offset + 8),
            )))
        offset += SA_ENTRY
    if offset < len(data):  # datos multicast encapsulados
        sections.append(Section(
            f"{key}_payload", "Datos encapsulados", offset, len(data) - offset,
            (hexa("value", "Paquete encapsulado (hex)", offset,
                  len(data) - offset),)))
    return sections


def _warn(code: str, message: str, header: str, field: str | None = None) -> Issue:
    return Issue(severity=Severity.WARNING, code=code, message=message,
                 header=header, field=field)


def rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    """Coherencia de cada TLV: tipo, longitud declarada y entradas SA."""
    issues: list[Issue] = []
    for section in sections:
        if section.key == "msdp_data":
            issues.append(_warn("msdp_trailing_data",
                                "Sobran bytes que no forman un TLV completo.",
                                section.key))
        if not _TLV_KEY.match(section.key):
            continue
        kind = section.slot("type").read_int(data)
        length = section.slot("length").read_int(data)
        if kind not in TYPES:
            issues.append(_warn("msdp_unknown_type",
                                f"El tipo MSDP {kind} no está asignado.",
                                section.key, "type"))
        if length < TLV_HEADER:
            issues.append(_warn("msdp_length_short",
                                "La longitud incluye los 3 bytes de la cabecera.",
                                section.key, "length"))
        elif section.length < length:
            issues.append(_warn(
                "msdp_tlv_truncated",
                f"El TLV declara {length} bytes y el segmento solo trae "
                f"{section.length}; ¿viene partido en otro segmento TCP?",
                section.key, "length"))
        if kind == 4 and length != TLV_HEADER:
            issues.append(_warn("msdp_keepalive_length",
                                "Un Keepalive mide exactamente 3 bytes.",
                                section.key, "length"))
        if kind == 1:
            issues += _sa_rules(section, sections, data, length)
    return issues


def _sa_rules(
    section: Section, sections: list[Section], data: bytes, length: int
) -> list[Issue]:
    count_slot = section.slot("count")
    if count_slot is None:
        return [_warn("msdp_sa_truncated", "Source-Active incompleto.",
                      section.key)]
    declared = count_slot.read_int(data)
    entries = [s for s in sections if s.key.startswith(f"{section.key}_e")]
    issues = []
    if declared != len(entries):
        issues.append(_warn(
            "msdp_sa_count_mismatch",
            f"Declara {declared} entradas pero trae {len(entries)}.",
            section.key, "count"))
    for entry in entries:
        group = IPv4Address(entry.slot("group").read(data))
        if not group.is_multicast:
            issues.append(_warn("msdp_sa_group_not_multicast",
                                "El grupo de la entrada no es multicast.",
                                entry.key, "group"))
    return issues


MSDP = MessageSpec(
    key="msdp",
    label="MSDP",
    layer=LayerName.APPLICATION,
    locate=locate_msdp,
    parse=parse,
    rules=(rules,),
)
