"""Análisis de paquetes capturados: disección, filtrado y resumen."""

from collections.abc import Callable

from scapy.layers.inet import (
    ICMP,
    IP,
    TCP,
    UDP,
)
from scapy.layers.inet6 import IPv6
from scapy.layers.l2 import (
    ARP,
    Ether,
)
from scapy.packet import Packet

from app.schemas import Protocols, PacketSummary
from .pcap_stream import RawPacket

LINKTYPE_ETHERNET = 1
IP_PROTO_IGMP = 2
IP_PROTO_PIM = 103
IGMP_TYPE_DVMRP = 0x13
MSDP_PORT = 639
UNKNOWN_PROTOCOL = "other"


class UnsupportedLinkTypeError(ValueError):
    """El PCAP usa un tipo de enlace distinto de Ethernet."""


def _is_igmp(packet: Packet) -> bool:
    return packet.haslayer(IP) and packet[IP].proto == IP_PROTO_IGMP


def _is_dvmrp(packet: Packet) -> bool:
    # DVMRP viaja dentro de IGMP; se distingue por el tipo del mensaje.
    return _is_igmp(packet) and bytes(packet[IP].payload)[:1] == bytes(
        [IGMP_TYPE_DVMRP]
    )


def _is_pim(packet: Packet) -> bool:
    return packet.haslayer(IP) and packet[IP].proto == IP_PROTO_PIM


def _is_msdp(packet: Packet) -> bool:
    # MSDP no es un protocolo propio: corre sobre TCP, puerto 639.
    if not packet.haslayer(TCP):
        return False
    tcp = packet[TCP]
    return MSDP_PORT in (tcp.sport, tcp.dport)


PROTOCOL_MATCHERS: dict[Protocols, Callable[[Packet], bool]] = {
    Protocols.ARP: lambda packet: packet.haslayer(ARP),
    Protocols.ICMP: lambda packet: packet.haslayer(ICMP),
    Protocols.IGMP: _is_igmp,
    Protocols.DVMRP: _is_dvmrp,
    Protocols.PIM: _is_pim,
    Protocols.MSDP: _is_msdp,
    Protocols.TCP: lambda packet: packet.haslayer(TCP),
    Protocols.UDP: lambda packet: packet.haslayer(UDP),
}

# Del más específico al más general: MSDP antes que TCP y DVMRP antes
# que IGMP, porque el primero es un caso particular del segundo.
_IDENTIFICATION_ORDER = (
    Protocols.MSDP,
    Protocols.DVMRP,
    Protocols.PIM,
    Protocols.IGMP,
    Protocols.ICMP,
    Protocols.TCP,
    Protocols.UDP,
    Protocols.ARP,
)


def dissect_packet(raw: RawPacket, link_type: int) -> Packet:
    """Convierte un paquete crudo en un objeto Scapy.
    
    Raises:
        UnsupportedLinkTypeError: Si el enlace no es Ethernet.
    """
    if link_type != LINKTYPE_ETHERNET:
        raise UnsupportedLinkTypeError(
            f"Tipo de enlace no soportado: {link_type}."
        )
    packet = Ether(raw.data)
    packet.time = raw.timestamp_ns / 1_000_000_000
    return packet


def matches_protocol(packet: Packet, protocol: Protocols) -> bool:
    """Indica si el paquete pertenece al protocolo elegido.
    
    Reproduce el criterio de los filtros BPF anteriores: elegir `tcp`
    incluye también MSDP, y elegir `igmp` incluye también DVMRP.
    """
    return PROTOCOL_MATCHERS[protocol](packet)


def identify_protocol(packet: Packet) -> str:
    """Devuelve el protocolo más específico que reconoce el paquete."""
    for protocol in _IDENTIFICATION_ORDER:
        if PROTOCOL_MATCHERS[protocol](packet):
            return protocol.value
    return UNKNOWN_PROTOCOL


def packet_endpoints(packet: Packet) -> tuple[str | None, str | None]:
    """Obtiene origen y destino según la capa más significativa."""
    if packet.haslayer(IP):
        return packet[IP].src, packet[IP].dst
    if packet.haslayer(IPv6):
        return packet[IPv6].src, packet[IPv6].dst
    if packet.haslayer(ARP):
        return packet[ARP].psrc, packet[ARP].pdst
    if packet.haslayer(Ether):
        return packet[Ether].src, packet[Ether].dst
    return None, None


def summarize_packet(number: int, raw: RawPacket, packet: Packet) -> PacketSummary:
    """Construye la fila de la tabla para un paquete capturado."""
    source, destination = packet_endpoints(packet)
    return PacketSummary(
        number=number,
        source=source,
        destination=destination,
        protocol=identify_protocol(packet),
        length=raw.original_length,
        summary=packet.summary(),
    )
