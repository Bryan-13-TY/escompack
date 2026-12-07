"""Pruebas del análisis de paquetes."""

import pytest
from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Packet, Padding, Raw

from app.schemas import Protocols
from app.services import (
    dissect_packet,
    identify_protocol,
    matches_protocol,
    packet_endpoints,
    summarize_packet,
    LINKTYPE_ETHERNET,
    UnsupportedLinkTypeError,
    RawPacket,
)


def _raw(packet: Packet) -> RawPacket:
    data = bytes(packet)
    return RawPacket(
        timestamp_ns=1_700_000_000_000_000_000,
        captured_length=len(data),
        original_length=len(data),
        data=data,
    )


def _dissect(packet: Packet) -> Packet:
    return dissect_packet(_raw(packet), LINKTYPE_ETHERNET)


CASES = [
    pytest.param(Ether() / ARP(psrc="10.0.0.1", pdst="10.0.0.2"), Protocols.ARP, id="arp"),
    pytest.param(Ether() / IP() / ICMP(), Protocols.ICMP, id="icmp"),
    pytest.param(Ether() / IP() / TCP(dport=80), Protocols.TCP, id="tcp"),
    pytest.param(Ether() / IP() / TCP(dport=639), Protocols.MSDP, id="msdp"),
    pytest.param(Ether() / IP() / UDP(dport=53), Protocols.UDP, id="udp"),
    pytest.param(Ether() / IP(proto=2) / Raw(b"\x11\x00\x00\x00"), Protocols.IGMP, id="igmp"),
    pytest.param(Ether() / IP(proto=2) / Raw(b"\x13\x00\x00\x00"), Protocols.DVMRP, id="dvmrp"),
    pytest.param(Ether() / IP(proto=103) / Raw(b"\x20\x00\x00\x00"), Protocols.PIM, id="pim"),
]


@pytest.mark.parametrize(("packet", "expected"), CASES)
def test_identify_protocol(packet: Packet, expected: Protocols) -> None:
    assert identify_protocol(_dissect(packet)) == expected.value


@pytest.mark.parametrize(("packet", "expected"), CASES)
def test_packet_matches_its_own_protocol(packet: Packet, expected: Protocols) -> None:
    assert matches_protocol(_dissect(packet), expected)


def test_specific_protocols_are_included_in_general_ones() -> None:
    dvmrp = _dissect(Ether() / IP(proto=2) / Raw(b"\x13\x00\x00\x00"))
    msdp = _dissect(Ether() / IP() / TCP(dport=639))
    assert matches_protocol(dvmrp, Protocols.IGMP)
    assert matches_protocol(msdp, Protocols.TCP)


def test_plain_tcp_is_not_msdp() -> None:
    assert not matches_protocol(_dissect(Ether() / IP() / TCP(dport=80)), Protocols.MSDP)


def test_endpoints_by_layer() -> None:
    arp = _dissect(Ether() / ARP(psrc="10.0.0.1", pdst="10.0.0.2"))
    icmp = _dissect(Ether() / IP(src="10.0.0.1", dst="10.0.0.2") / ICMP())
    ether = _dissect(
        Ether(src="00:11:22:33:44:55", dst="ff:ff:ff:ff:ff:ff") / Raw(b"x")
    )
    assert packet_endpoints(arp) == ("10.0.0.1", "10.0.0.2")
    assert packet_endpoints(icmp) == ("10.0.0.1", "10.0.0.2")
    assert packet_endpoints(ether) == ("00:11:22:33:44:55", "ff:ff:ff:ff:ff:ff")


def test_summary_of_arp_with_padding() -> None:
    """Regresión: un ARP con relleno hacía faltar `pkt[0][1].src`."""
    packet = Ether() / ARP(psrc="10.0.0.1", pdst="10.0.0.2" / Padding(b"\x00" * 18))
    raw = _raw(packet)
    summary = summarize_packet(3, raw, dissect_packet(raw, LINKTYPE_ETHERNET))
    assert summary.number == 3
    assert summary.source == "10.0.0.1"
    assert summary.protocol == "arp"
    assert summary.length == raw.original_length


def test_non_ethernet_link_is_rejected() -> None:
    with pytest.raises(UnsupportedLinkTypeError):
        dissect_packet(_raw(Ether() / IP()), link_type=113)
