"""PIM (RFC 7761 para el modo disperso y RFC 3973 para el denso).

PIM viaja directo sobre IPv4 (protocolo 103). Se interpreta a fondo el
mensaje *Hello* y sus opciones, que es lo que generan los routers en
reposo; los demás tipos se muestran como bytes.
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
    rest_section,
    uint,
)
from .model import Issue, LayerName, Severity

IP_PROTO_PIM = 103
ALL_PIM_ROUTERS = IPv4Address("224.0.0.13")

TYPES = {
    0: "Hello", 1: "Register", 2: "Register-Stop", 3: "Join/Prune",
    4: "Bootstrap", 5: "Assert", 6: "Graft", 7: "Graft-Ack",
    8: "Candidate-RP-Advertisement", 9: "State Refresh",
}
OPTIONS = {
    1: "Holdtime", 2: "LAN Prune Delay", 18: "Deprecated", 19: "DR Priority",
    20: "Generation ID", 21: "State Refresh Capable", 24: "Address List",
}
HELLO_HEADER = 4  # tipo y longitud de cada opción
# Tamaño del valor que se espera de cada opción con formato conocido.
_OPTION_SIZE = {1: 2, 2: 4, 19: 4, 20: 4, 21: 4}


def locate_pim(packet: Packet) -> Packet | None:
    """``Raw`` que lleva un mensaje PIM."""
    ip = packet.getlayer(IP)
    if ip is None or ip.proto != IP_PROTO_PIM or ip.frag:
        return None
    payload = ip.payload
    if type(payload) is not Raw or not payload.load:
        return None
    return payload


def parse(data: bytes) -> list[Section]:
    """Describe un mensaje PIM como secciones."""
    slots = [
        uint("version", "Versión", 0, 1, mask=0xF0),
        uint("type", "Tipo", 0, 1, mask=0x0F, names=TYPES),
    ]
    if fits(data, 1, 3):
        slots += [uint("reserved", "Reservado", 1, 1), checksum(2)]
        end = 4
    else:
        end = len(data)
    sections = [Section("pim", "PIM", 0, end, tuple(slots))]
    if end == 4 and data[0] & 0x0F == 0:
        options, end = _parse_options(data, end)
        sections += options
    return sections + rest_section("pim_data", "Cuerpo del mensaje", data, end)


def _parse_options(data: bytes, offset: int) -> tuple[list[Section], int]:
    sections: list[Section] = []
    index = 0
    while fits(data, offset, HELLO_HEADER):
        kind = int.from_bytes(data[offset : offset + 2], "big")
        length = int.from_bytes(data[offset + 2 : offset + 4], "big")
        value_at = offset + HELLO_HEADER
        size = min(length, len(data) - value_at)
        slots = [
            uint("opt_type", "Tipo de opción", offset, 2, names=OPTIONS),
            uint("opt_len", "Longitud del valor", offset + 2, 2),
            *_option_value(kind, length, value_at, size),
        ]
        sections.append(
            Section(f"pim_opt{index}", f"Opción {index + 1}: "
                    f"{OPTIONS.get(kind, f'tipo {kind}')}", offset,
                    HELLO_HEADER + size, tuple(slots))
        )
        offset, index = value_at + size, index + 1
    return sections, offset


def _option_value(kind: int, length: int, at: int, size: int):
    """Campos del valor de una opción; bytes sueltos si no coincide el tamaño."""
    if size != length or _OPTION_SIZE.get(kind) != length:
        return [hexa("value", "Valor (hex)", at, size)] if size else []
    match kind:
        case 1:
            return [uint("holdtime", "Holdtime (s; 65535 = nunca expira)", at, 2)]
        case 2:
            return [
                uint("lan_t", "Bit T (supresión de Join)", at, 2, mask=0x8000),
                uint("lan_delay", "Retardo de propagación (ms)", at, 2,
                     mask=0x7FFF),
                uint("lan_override", "Intervalo de anulación (ms)", at + 2, 2),
            ]
        case 19:
            return [uint("priority", "Prioridad del DR", at, 4)]
        case 20:
            return [uint("genid", "Generation ID", at, 4)]
        case 21:
            return [
                uint("sr_version", "Versión de State Refresh", at, 1),
                uint("sr_interval", "Intervalo (s)", at + 1, 1),
                uint("sr_reserved", "Reservado", at + 2, 2),
            ]
    return []


def span(data: bytes) -> int:
    """Bytes que cubre el checksum: en un Register, solo el encabezado."""
    return min(8, len(data)) if data and data[0] & 0x0F == 1 else len(data)


def _warn(code: str, message: str, header: str, field: str | None = None) -> Issue:
    return Issue(severity=Severity.WARNING, code=code, message=message,
                 header=header, field=field)


def rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    """Coherencia del mensaje PIM consigo mismo y con la cabecera IP."""
    if len(data) < 4:
        return [_warn("pim_truncated", "Un mensaje PIM mide al menos 4 bytes.",
                      "pim")]
    ip = packet[IP]
    issues: list[Issue] = []
    if data[0] >> 4 != 2:
        issues.append(_warn("pim_version", "La versión de PIM debe ser 2.",
                            "pim", "version"))
    kind = data[0] & 0x0F
    if kind not in TYPES:
        issues.append(_warn("pim_unknown_type", f"El tipo PIM {kind} no está asignado.",
                            "pim", "type"))
    if kind == 0:
        if IPv4Address(ip.dst) != ALL_PIM_ROUTERS:
            issues.append(_warn("pim_hello_dst",
                                "Un Hello se envía a 224.0.0.13.", "ipv4", "dst"))
        if ip.ttl != 1:
            issues.append(_warn("pim_hello_ttl", "Un Hello se envía con TTL 1.",
                                "ipv4", "ttl"))
        issues += _option_rules(sections, data)
    return issues


def _option_rules(sections: list[Section], data: bytes) -> list[Issue]:
    issues: list[Issue] = []
    for section in sections:
        if not section.key.startswith("pim_opt"):
            continue
        length = section.slot("opt_len")
        kind = section.slot("opt_type")
        if length is None or kind is None:
            continue
        declared, option = length.read_int(data), kind.read_int(data)
        present = section.length - HELLO_HEADER
        if declared != present:
            issues.append(_warn(
                "pim_option_truncated",
                f"La opción declara {declared} bytes pero el mensaje trae "
                f"{present}.", section.key, "opt_len"))
        elif option in _OPTION_SIZE and declared != _OPTION_SIZE[option]:
            issues.append(_warn(
                "pim_option_length",
                f"La opción {OPTIONS[option]} mide {_OPTION_SIZE[option]} bytes, "
                f"no {declared}.", section.key, "opt_len"))
        elif option not in OPTIONS:
            issues.append(_warn("pim_unknown_option",
                                f"La opción {option} no está asignada.",
                                section.key, "opt_type"))
    if any(s.key == "pim_data" for s in sections):
        issues.append(_warn("pim_trailing_data",
                            "Sobran bytes después de la última opción.", "pim_data"))
    return issues


PIM = MessageSpec(
    key="pim",
    label="PIM",
    layer=LayerName.INTERNET,
    locate=locate_pim,
    parse=parse,
    rules=(rules,),
    checksum_section="pim",
    checksum_span=span,
)
