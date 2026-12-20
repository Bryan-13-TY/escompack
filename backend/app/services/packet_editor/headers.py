"""Catálogo de encabezados editables y sus reglas de validación.

Cada encabezado (:class:`HeaderSpec`) declara sus campos
(:class:`FieldSpec`), la capa TCP/IP a la que pertenece y las reglas que
generan advertencias. Para soportar un protocolo nuevo basta con agregar
su ``HeaderSpec`` a :data:`HEADERS`; el motor no cambia.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from ipaddress import IPv4Address

from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Packet, Raw

from .dvmrp import DVMRP
from .igmp import IGMP
from .messages import MessageSpec
from .model import FieldKind, FieldMode, Issue, LayerName, Severity
from .msdp import MSDP
from .options import IPV4_OPTIONS, TCP_OPTIONS, OptionsSpec
from .pim import PIM

Rule = Callable[[Packet], list[Issue]]


@dataclass(frozen=True)
class FieldSpec:
    """Descripción de un campo editable de un encabezado.

    :ivar key: Identificador estable que usa la API.
    :ivar attr: Nombre del campo en Scapy.
    :ivar bits: Ancho de un campo ``UINT``.
    :ivar flag_bits: Bit de cada bandera de un campo ``FLAGS``.
    :ivar when: Condición opcional; el campo solo existe si se cumple
        (p. ej. ``id``/``seq`` de ICMP solo en eco).
    :ivar recalculable: Condición opcional para un campo ``AUTO``; si no
        se cumple, Scapy no sabría calcularlo y el campo se trata como
        editable (p. ej. el EtherType de una trama que no lleva IPv4).
    """

    key: str
    label: str
    attr: str
    kind: FieldKind
    mode: FieldMode = FieldMode.EDITABLE
    bits: int | None = None
    flag_bits: dict[str, int] = field(default_factory=dict)
    when: Callable[[Packet], bool] | None = None
    recalculable: Callable[[Packet], bool] | None = None


@dataclass(frozen=True)
class HeaderSpec:
    """Descripción de un encabezado: clase de Scapy, capa, campos y reglas.

    :ivar options: Lista de opciones del encabezado (IPv4 y TCP), que se
        edita sobre sus bytes y se muestra como secciones propias.
    """

    key: str
    label: str
    layer: LayerName
    scapy_class: type[Packet]
    fields: tuple[FieldSpec, ...]
    rules: tuple[Rule, ...] = ()
    normalize: Callable[[Packet], None] | None = None
    options: OptionsSpec | None = None


def _issue(
    severity: Severity,
    code: str,
    message: str,
    header: str,
    field_key: str | None = None,
) -> Issue:
    return Issue(
        severity=severity, code=code, message=message, header=header, field=field_key
    )


def _is_multicast_mac(mac: str) -> bool:
    return bool(int(mac.split(":")[0], 16) & 1)


def _multicast_mac_for(ip: IPv4Address) -> str:
    """MAC multicast que le corresponde a una IP multicast (RFC 1112)."""
    low23 = int(ip) & 0x7FFFFF
    return "01:00:5e:{:02x}:{:02x}:{:02x}".format(
        (low23 >> 16) & 0x7F, (low23 >> 8) & 0xFF, low23 & 0xFF
    )


# --- Ethernet ------------------------------------------------------------

def _ethernet_rules(packet: Packet) -> list[Issue]:
    ether = packet[Ether]
    issues: list[Issue] = []
    if _is_multicast_mac(ether.src):
        issues.append(
            _issue(
                Severity.WARNING,
                "eth_src_multicast",
                "La MAC origen es multicast o broadcast; una estación "
                "normal nunca la usa como origen.",
                "ethernet",
                "src",
            )
        )
    return issues


def _link_ip_rules(packet: Packet) -> list[Issue]:
    """Coherencia entre la MAC destino y la IP destino multicast."""
    if not packet.haslayer(IP):
        return []
    ether, ip = packet[Ether], packet[IP]
    destination = IPv4Address(ip.dst)
    if destination.is_multicast:
        expected = _multicast_mac_for(destination)
        if ether.dst.lower() != expected:
            return [
                _issue(
                    Severity.WARNING,
                    "mac_ip_multicast_mismatch",
                    f"La IP destino {destination} es multicast: su MAC "
                    f"debería ser {expected}.",
                    "ethernet",
                    "dst",
                )
            ]
    elif ether.dst.lower().startswith("01:00:5e"):
        return [
            _issue(
                Severity.WARNING,
                "mac_multicast_ip_unicast",
                "La MAC destino es multicast IPv4 pero la IP destino no lo es.",
                "ethernet",
                "dst",
            )
        ]
    return []


ETHERNET = HeaderSpec(
    key="ethernet",
    label="Ethernet",
    layer=LayerName.LINK,
    scapy_class=Ether,
    fields=(
        FieldSpec("dst", "MAC destino", "dst", FieldKind.MAC),
        FieldSpec("src", "MAC origen", "src", FieldKind.MAC),
        FieldSpec(
            "type", "EtherType", "type", FieldKind.UINT, FieldMode.AUTO, bits=16,
            recalculable=lambda packet: isinstance(packet[Ether].payload, (IP, ARP)),
        ),
    ),
    rules=(_ethernet_rules, _link_ip_rules),
)


# --- IPv4 ----------------------------------------------------------------

IPV4_FLAG_BITS = {"RF": 0b100, "DF": 0b010, "MF": 0b001}


def _ipv4_rules(packet: Packet) -> list[Issue]:
    ip = packet[IP]
    issues: list[Issue] = []
    if ip.ttl == 0:
        issues.append(
            _issue(
                Severity.WARNING,
                "ip_ttl_zero",
                "Con TTL 0 el paquete es descartado por el primer router.",
                "ipv4",
                "ttl",
            )
        )
    source = IPv4Address(ip.src)
    if source.is_multicast or ip.src == "255.255.255.255":
        issues.append(
            _issue(
                Severity.WARNING,
                "ip_src_not_unicast",
                "La IP origen es multicast o broadcast; no es una dirección "
                "de origen válida.",
                "ipv4",
                "src",
            )
        )
    if ip.src == ip.dst:
        issues.append(
            _issue(
                Severity.WARNING,
                "ip_src_equals_dst",
                "La IP origen y la destino son iguales.",
                "ipv4",
                "dst",
            )
        )
    flags = int(ip.flags)
    if flags & IPV4_FLAG_BITS["DF"] and flags & IPV4_FLAG_BITS["MF"]:
        issues.append(
            _issue(
                Severity.WARNING,
                "ip_df_and_mf",
                "DF (no fragmentar) y MF (más fragmentos) son contradictorias.",
                "ipv4",
                "flags",
            )
        )
    if flags & IPV4_FLAG_BITS["RF"]:
        issues.append(
            _issue(
                Severity.WARNING,
                "ip_reserved_flag",
                "El bit reservado de las banderas debe ser 0.",
                "ipv4",
                "flags",
            )
        )
    return issues


IPV4 = HeaderSpec(
    key="ipv4",
    label="IPv4",
    layer=LayerName.INTERNET,
    scapy_class=IP,
    fields=(
        FieldSpec("version", "Versión", "version", FieldKind.UINT,
                  FieldMode.READONLY, bits=4),
        FieldSpec("ihl", "IHL", "ihl", FieldKind.UINT, FieldMode.AUTO, bits=4),
        FieldSpec("tos", "DSCP/ECN (ToS)", "tos", FieldKind.UINT, bits=8),
        FieldSpec("len", "Longitud total", "len", FieldKind.UINT,
                  FieldMode.AUTO, bits=16),
        FieldSpec("id", "Identificación", "id", FieldKind.UINT, bits=16),
        FieldSpec("flags", "Banderas", "flags", FieldKind.FLAGS,
                  flag_bits=IPV4_FLAG_BITS),
        FieldSpec("frag", "Offset de fragmento", "frag", FieldKind.UINT, bits=13),
        FieldSpec("ttl", "TTL", "ttl", FieldKind.UINT, bits=8),
        FieldSpec("proto", "Protocolo", "proto", FieldKind.UINT,
                  FieldMode.AUTO, bits=8,
                  recalculable=lambda packet: isinstance(packet[IP].payload, (ICMP, TCP, UDP))),
        FieldSpec("chksum", "Checksum", "chksum", FieldKind.UINT,
                  FieldMode.AUTO, bits=16),
        FieldSpec("src", "IP origen", "src", FieldKind.IPV4),
        FieldSpec("dst", "IP destino", "dst", FieldKind.IPV4),
    ),
    rules=(_ipv4_rules,),
    options=IPV4_OPTIONS,
)


# --- ICMP ----------------------------------------------------------------

ICMP_ECHO_TYPES = (0, 8)

# Pares (tipo, código) definidos por la IANA para ICMPv4.
_ICMP_KNOWN_CODES: dict[int, range] = {
    0: range(1), 3: range(16), 4: range(1), 5: range(4), 8: range(1),
    9: range(1), 10: range(1), 11: range(2), 12: range(3), 13: range(1),
    14: range(1), 17: range(1), 18: range(1),
}


def _is_echo(packet: Packet) -> bool:
    return packet[ICMP].type in ICMP_ECHO_TYPES


def _icmp_rules(packet: Packet) -> list[Issue]:
    icmp = packet[ICMP]
    codes = _ICMP_KNOWN_CODES.get(icmp.type)
    if codes is None:
        return [
            _issue(
                Severity.WARNING,
                "icmp_unknown_type",
                f"El tipo ICMP {icmp.type} no está asignado o está en desuso.",
                "icmp",
                "type",
            )
        ]
    if icmp.code not in codes:
        return [
            _issue(
                Severity.WARNING,
                "icmp_unknown_code",
                f"El código {icmp.code} no existe para el tipo ICMP {icmp.type}.",
                "icmp",
                "code",
            )
        ]
    return []


def _normalize_icmp(layer: Packet) -> None:
    """Quita el campo ``unused`` vacío que deja la disección.

    Al leer un eco, Scapy guarda ``unused = b""``. Si el usuario cambia el
    tipo a otro, ese valor ya no es un entero y Scapy no puede construir
    el encabezado; sin él, usa su valor por omisión.
    """
    if layer.fields.get("unused") == b"":
        layer.delfieldval("unused")


ICMP_HEADER = HeaderSpec(
    key="icmp",
    label="ICMP",
    layer=LayerName.INTERNET,
    scapy_class=ICMP,
    fields=(
        FieldSpec("type", "Tipo", "type", FieldKind.UINT, bits=8),
        FieldSpec("code", "Código", "code", FieldKind.UINT, bits=8),
        FieldSpec("chksum", "Checksum", "chksum", FieldKind.UINT,
                  FieldMode.AUTO, bits=16),
        FieldSpec("id", "Identificador", "id", FieldKind.UINT, bits=16,
                  when=_is_echo),
        FieldSpec("seq", "Secuencia", "seq", FieldKind.UINT, bits=16,
                  when=_is_echo),
    ),
    rules=(_icmp_rules,),
    normalize=_normalize_icmp,
)


# --- TCP -----------------------------------------------------------------

TCP_FLAG_BITS = {
    "FIN": 0x01, "SYN": 0x02, "RST": 0x04, "PSH": 0x08,
    "ACK": 0x10, "URG": 0x20, "ECE": 0x40, "CWR": 0x80,
}


def _tcp_rules(packet: Packet) -> list[Issue]:
    tcp = packet[TCP]
    flags = int(tcp.flags)
    issues: list[Issue] = []
    for attr, label in (("sport", "origen"), ("dport", "destino")):
        if getattr(tcp, attr) == 0:
            issues.append(
                _issue(Severity.WARNING, "tcp_port_zero",
                       f"El puerto {label} 0 está reservado.", "tcp", attr)
            )
    if flags & TCP_FLAG_BITS["SYN"] and flags & TCP_FLAG_BITS["FIN"]:
        issues.append(
            _issue(Severity.WARNING, "tcp_syn_fin",
                   "SYN y FIN a la vez no forman parte de ninguna conexión "
                   "válida.", "tcp", "flags")
        )
    if flags & TCP_FLAG_BITS["SYN"] and flags & TCP_FLAG_BITS["RST"]:
        issues.append(
            _issue(Severity.WARNING, "tcp_syn_rst",
                   "SYN y RST a la vez son contradictorias.", "tcp", "flags")
        )
    return issues


TCP_HEADER = HeaderSpec(
    key="tcp",
    label="TCP",
    layer=LayerName.TRANSPORT,
    scapy_class=TCP,
    fields=(
        FieldSpec("sport", "Puerto origen", "sport", FieldKind.UINT, bits=16),
        FieldSpec("dport", "Puerto destino", "dport", FieldKind.UINT, bits=16),
        FieldSpec("seq", "Número de secuencia", "seq", FieldKind.UINT, bits=32),
        FieldSpec("ack", "Número de confirmación", "ack", FieldKind.UINT, bits=32),
        FieldSpec("dataofs", "Longitud del encabezado (palabras)", "dataofs",
                  FieldKind.UINT, FieldMode.AUTO, bits=4),
        FieldSpec("flags", "Banderas", "flags", FieldKind.FLAGS,
                  flag_bits=TCP_FLAG_BITS),
        FieldSpec("window", "Ventana", "window", FieldKind.UINT, bits=16),
        FieldSpec("chksum", "Checksum", "chksum", FieldKind.UINT,
                  FieldMode.AUTO, bits=16,
                  recalculable=lambda packet: type(packet[TCP].underlayer) is IP),
        FieldSpec("urgptr", "Puntero urgente", "urgptr", FieldKind.UINT, bits=16),
    ),
    rules=(_tcp_rules,),
    options=TCP_OPTIONS,
)


# --- ARP -----------------------------------------------------------------

ARP_OPERATIONS = {1: "solicitud", 2: "respuesta"}


def _is_ethernet_ipv4(packet: Packet) -> bool:
    """``True`` si las direcciones de ARP se leen como MAC e IPv4.

    Con otro tipo de hardware o de protocolo (o longitudes forzadas),
    Scapy entrega las direcciones como bytes sueltos: no se muestran ni se
    editan como MAC o IP.
    """
    arp = packet[ARP]
    return all(isinstance(getattr(arp, a), str) for a in ("hwsrc", "hwdst", "psrc", "pdst"))


def _arp_rules(packet: Packet) -> list[Issue]:
    arp, ether = packet[ARP], packet[Ether]
    issues: list[Issue] = []
    if arp.op not in ARP_OPERATIONS:
        issues.append(
            _issue(Severity.WARNING, "arp_unknown_op",
                   f"La operación {arp.op} no es 1 (solicitud) ni 2 (respuesta).",
                   "arp", "op")
        )
    if arp.hwtype != 1 or arp.ptype != 0x0800:
        issues.append(
            _issue(Severity.WARNING, "arp_unsupported_types",
                   "Solo se interpreta ARP de Ethernet (tipo 1) con IPv4 "
                   "(0x0800); los demás valores no son los habituales.",
                   "arp", "hwtype")
        )
    if not _is_ethernet_ipv4(packet):
        return issues
    if arp.hwsrc.lower() != ether.src.lower():
        issues.append(
            _issue(Severity.WARNING, "arp_mac_mismatch",
                   "La MAC origen de ARP no coincide con la de Ethernet.",
                   "arp", "hwsrc")
        )
    if _is_multicast_mac(str(arp.hwsrc)):
        issues.append(
            _issue(Severity.WARNING, "arp_hwsrc_multicast",
                   "La MAC origen es multicast o broadcast.", "arp", "hwsrc")
        )
    source = IPv4Address(arp.psrc)
    if source.is_multicast or arp.psrc == "255.255.255.255":
        issues.append(
            _issue(Severity.WARNING, "arp_psrc_not_unicast",
                   "La IP origen es multicast o broadcast.", "arp", "psrc")
        )
    if arp.op == 1 and ether.dst.lower() != "ff:ff:ff:ff:ff:ff":
        issues.append(
            _issue(Severity.WARNING, "arp_request_not_broadcast",
                   "Una solicitud ARP se envía a la MAC de broadcast.",
                   "ethernet", "dst")
        )
    if arp.op == 2 and arp.hwdst.lower() != ether.dst.lower():
        issues.append(
            _issue(Severity.WARNING, "arp_reply_dst_mismatch",
                   "En una respuesta, la MAC destino de ARP debe ser la de "
                   "Ethernet.", "arp", "hwdst")
        )
    return issues


ARP_HEADER = HeaderSpec(
    key="arp",
    label="ARP",
    layer=LayerName.LINK,
    scapy_class=ARP,
    fields=(
        # Solo lectura: cambiar el tipo haría que Scapy reescribiera las
        # direcciones con otro formato, alterando bytes que no se tocaron.
        FieldSpec("hwtype", "Tipo de hardware", "hwtype", FieldKind.UINT,
                  FieldMode.READONLY, bits=16),
        FieldSpec("ptype", "Tipo de protocolo", "ptype", FieldKind.UINT,
                  FieldMode.READONLY, bits=16),
        # También de solo lectura: con otra longitud Scapy reescribe las
        # direcciones como texto en lugar de conservar sus bytes.
        FieldSpec("hwlen", "Longitud de MAC", "hwlen", FieldKind.UINT,
                  FieldMode.READONLY, bits=8),
        FieldSpec("plen", "Longitud de IP", "plen", FieldKind.UINT,
                  FieldMode.READONLY, bits=8),
        FieldSpec("op", "Operación", "op", FieldKind.UINT, bits=16),
        FieldSpec("hwsrc", "MAC origen", "hwsrc", FieldKind.MAC,
                  when=_is_ethernet_ipv4),
        FieldSpec("psrc", "IP origen", "psrc", FieldKind.IPV4,
                  when=_is_ethernet_ipv4),
        FieldSpec("hwdst", "MAC destino", "hwdst", FieldKind.MAC,
                  when=_is_ethernet_ipv4),
        FieldSpec("pdst", "IP destino", "pdst", FieldKind.IPV4,
                  when=_is_ethernet_ipv4),
    ),
    rules=(_arp_rules,),
)


# --- UDP -----------------------------------------------------------------

def _udp_rules(packet: Packet) -> list[Issue]:
    udp = packet[UDP]
    issues: list[Issue] = []
    if udp.dport == 0:
        issues.append(
            _issue(Severity.WARNING, "udp_dport_zero",
                   "El puerto destino 0 está reservado.", "udp", "dport")
        )
    if udp.chksum == 0:
        issues.append(
            _issue(Severity.INFO, "udp_checksum_disabled",
                   "El checksum 0 significa «sin checksum» en UDP sobre IPv4.",
                   "udp", "chksum")
        )
    return issues


UDP_HEADER = HeaderSpec(
    key="udp",
    label="UDP",
    layer=LayerName.TRANSPORT,
    scapy_class=UDP,
    fields=(
        FieldSpec("sport", "Puerto origen", "sport", FieldKind.UINT, bits=16),
        FieldSpec("dport", "Puerto destino", "dport", FieldKind.UINT, bits=16),
        FieldSpec("len", "Longitud", "len", FieldKind.UINT, FieldMode.AUTO, bits=16),
        FieldSpec("chksum", "Checksum", "chksum", FieldKind.UINT,
                  FieldMode.AUTO, bits=16,
                  recalculable=lambda packet: type(packet[UDP].underlayer) is IP),
    ),
    rules=(_udp_rules,),
)


# --- Carga (aplicación) ----------------------------------------------------

PAYLOAD = HeaderSpec(
    key="payload",
    label="Datos",
    layer=LayerName.APPLICATION,
    scapy_class=Raw,
    fields=(FieldSpec("data", "Datos (hex)", "load", FieldKind.HEX),),
)

HEADERS: tuple[HeaderSpec, ...] = (
    ETHERNET, ARP_HEADER, IPV4, ICMP_HEADER, TCP_HEADER, UDP_HEADER, PAYLOAD
)
HEADERS_BY_KEY: dict[str, HeaderSpec] = {spec.key: spec for spec in HEADERS}


# --- Mensajes editados sobre bytes ---------------------------------------

MESSAGES: tuple[MessageSpec, ...] = (IGMP, DVMRP, PIM, MSDP)
