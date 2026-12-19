"""Pruebas de ARP y UDP en el motor de edición."""

from pathlib import Path

import pytest
from scapy.layers.inet import IP, UDP
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Raw
from scapy.utils import rdpcap

from app.services.packet_editor import FieldChange, PacketEditor, Severity
from app.services.packet_editor.model import FieldMode, PacketView

PC1, PC2 = "00:50:79:66:68:00", "00:50:79:66:68:01"
editor = PacketEditor()


def _padded(frame: bytes) -> bytes:
    """Como la manda una tarjeta de red: mínimo 60 bytes."""
    return frame + b"\x00" * max(0, 60 - len(frame))


def _request() -> bytes:
    return _padded(bytes(
        Ether(src=PC1, dst="ff:ff:ff:ff:ff:ff")
        / ARP(op=1, hwsrc=PC1, psrc="192.168.1.1",
              hwdst="00:00:00:00:00:00", pdst="192.168.1.2")
    ))


def _reply() -> bytes:
    return _padded(bytes(
        Ether(src=PC2, dst=PC1)
        / ARP(op=2, hwsrc=PC2, psrc="192.168.1.2", hwdst=PC1, pdst="192.168.1.1")
    ))


def _udp(payload: bytes = b"datos") -> bytes:
    return bytes(
        Ether(src=PC1, dst=PC2)
        / IP(src="192.168.1.1", dst="192.168.1.2")
        / UDP(sport=5000, dport=5001)
        / Raw(payload)
    )


def _change(header: str, field: str, value: object, manual: bool = False) -> FieldChange:
    return FieldChange(header=header, field=field, value=value, manual=manual)


def _field(view: PacketView, header: str, key: str):
    for layer in view.layers:
        for h in layer.headers:
            if h.key == header:
                return next(f for f in h.fields if f.key == key)
    raise AssertionError(f"{header}.{key} no está en la vista")


def _codes(issues, severity: Severity | None = None) -> set[str]:
    return {i.code for i in issues if severity is None or i.severity == severity}


# --- ARP -------------------------------------------------------------------

def test_arp_is_in_the_link_layer_with_all_its_fields() -> None:
    view = editor.dissect(_request())

    assert [h.key for h in view.layers[0].headers] == ["ethernet", "arp"]
    assert [h.key for h in view.layers[1].headers] == []
    assert _field(view, "arp", "op").value == 1
    assert _field(view, "arp", "hwsrc").value == PC1
    assert _field(view, "arp", "pdst").value == "192.168.1.2"
    assert _field(view, "ethernet", "type").mode is FieldMode.AUTO  # ahora se calcula


@pytest.mark.parametrize("frame", [_request(), _reply()], ids=["request", "reply"])
def test_real_arp_frames_raise_no_warnings_and_keep_their_bytes(frame: bytes) -> None:
    assert editor.validate(frame) == []

    outcome = editor.apply(frame, [_change("arp", "op", editor.dissect(frame).layers[0]
                                           .headers[1].fields[4].value)])

    assert outcome.data == frame  # incluido el relleno de Ethernet


def test_editing_an_arp_field_keeps_the_ethernet_padding() -> None:
    frame = _request()

    outcome = editor.apply(frame, [_change("arp", "pdst", "192.168.1.77")])

    assert outcome.data is not None and len(outcome.data) == 60
    assert outcome.data[38:42] == bytes([192, 168, 1, 77])
    assert outcome.data[42:] == frame[42:]
    assert outcome.result.issues == []


def test_arp_mac_must_match_ethernet() -> None:
    outcome = editor.apply(_request(), [_change("arp", "hwsrc", "aa:bb:cc:dd:ee:ff")])

    assert "arp_mac_mismatch" in _codes(outcome.result.issues, Severity.WARNING)


def test_arp_operation_and_address_rules() -> None:
    unknown_op = editor.apply(_request(), [_change("arp", "op", 9)])
    multicast = editor.apply(_request(), [_change("arp", "psrc", "224.0.0.1")])
    unicast_request = editor.apply(_request(), [_change("ethernet", "dst", PC2)])
    reply_mismatch = editor.apply(_reply(), [_change("arp", "hwdst", PC2)])
    hw_multicast = editor.apply(
        _request(), [_change("arp", "hwsrc", "01:00:5e:00:00:01"),
                     _change("ethernet", "src", "01:00:5e:00:00:01")]
    )

    assert "arp_unknown_op" in _codes(unknown_op.result.issues)
    assert "arp_psrc_not_unicast" in _codes(multicast.result.issues)
    assert "arp_request_not_broadcast" in _codes(unicast_request.result.issues)
    assert "arp_reply_dst_mismatch" in _codes(reply_mismatch.result.issues)
    assert "arp_hwsrc_multicast" in _codes(hw_multicast.result.issues)


def test_arp_length_fields_are_read_only() -> None:
    view = editor.dissect(_request())

    assert _field(view, "arp", "hwlen").mode is FieldMode.READONLY
    for field in ("hwlen", "plen"):
        outcome = editor.apply(_request(), [_change("arp", field, 8, manual=True)])
        assert outcome.result.issues[0].code == "readonly"


def test_addresses_of_a_non_ethernet_arp_cannot_be_edited_as_mac_or_ip() -> None:
    odd = bytes(Ether(src=PC1, dst="ff:ff:ff:ff:ff:ff") / ARP(hwtype=7, hwlen=6, hwsrc=b"\x01" * 6))
    outcome = editor.apply(odd, [_change("arp", "hwsrc", PC1)])

    assert outcome.result.issues[0].code in {"field_unavailable", "unknown_field"}
    assert "arp_unsupported_types" in _codes(editor.validate(odd))


def test_arp_hardware_and_protocol_types_are_read_only() -> None:
    outcome = editor.apply(_request(), [_change("arp", "hwtype", 6)])

    assert outcome.result.issues[0].code == "readonly"


def test_forcing_the_ethertype_of_an_arp_frame_stops_it_being_read_as_arp() -> None:
    outcome = editor.apply(_request(), [_change("ethernet", "type", 0x1234, manual=True)])

    assert outcome.data is not None and outcome.data[12:14] == b"\x12\x34"
    assert outcome.data[14:] == _request()[14:]  # el resto no se toca
    assert all(h.key != "arp" for l in outcome.result.packet.layers for h in l.headers)


# --- UDP -------------------------------------------------------------------

def test_udp_header_fields_and_offsets() -> None:
    frame = _udp()
    view = editor.dissect(frame)
    header = next(h for l in view.layers for h in l.headers if h.key == "udp")

    assert [h.key for h in view.layers[2].headers] == ["udp"]
    assert (_field(view, "udp", "sport").value, _field(view, "udp", "dport").value) == (5000, 5001)
    assert _field(view, "udp", "len").value == 13
    assert _field(view, "udp", "len").mode is FieldMode.AUTO
    assert frame[header.offset : header.offset + 2] == (5000).to_bytes(2, "big")
    assert header.length == 8
    assert editor.validate(frame) == []


def test_editing_a_port_recalculates_the_udp_checksum() -> None:
    frame = _udp()

    outcome = editor.apply(frame, [_change("udp", "dport", 5002)])

    parsed = Ether(outcome.data)
    reference = Ether(outcome.data)
    reference[UDP].chksum = None
    assert parsed[UDP].dport == 5002
    assert parsed[UDP].chksum == Ether(bytes(reference))[UDP].chksum != Ether(frame)[UDP].chksum
    assert "auto_inconsistent" not in _codes(outcome.result.issues)


def test_changing_the_payload_updates_the_udp_length() -> None:
    outcome = editor.apply(_udp(), [_change("payload", "data", "00" * 20)])

    packet = Ether(outcome.data)
    assert packet[UDP].len == 28 and packet[IP].len == 48
    assert "auto_inconsistent" not in _codes(outcome.result.issues)


def test_changing_the_ip_addresses_fixes_the_udp_checksum() -> None:
    outcome = editor.apply(_udp(), [_change("ipv4", "src", "10.9.9.9")])

    assert "auto_inconsistent" not in _codes(outcome.result.issues)


def test_forcing_the_udp_checksum_and_length() -> None:
    outcome = editor.apply(
        _udp(), [_change("udp", "chksum", 0, manual=True), _change("udp", "len", 3, manual=True)]
    )

    packet = Ether(outcome.data)
    assert (packet[UDP].chksum, packet[UDP].len) == (0, 3)
    assert "auto_inconsistent" in _codes(outcome.result.issues, Severity.WARNING)
    assert "udp_checksum_disabled" in _codes(outcome.result.issues, Severity.INFO)


def test_udp_destination_port_zero_warns() -> None:
    outcome = editor.apply(_udp(), [_change("udp", "dport", 0)])

    assert "udp_dport_zero" in _codes(outcome.result.issues)


def test_udp_payload_of_a_well_known_port_stays_as_plain_data() -> None:
    # Scapy interpretaría el puerto 53 como DNS y lo reconstruiría; el motor
    # lo deja como bytes para no alterar nada.
    frame = bytes(
        Ether(src=PC1, dst=PC2) / IP(src="192.168.1.1", dst="192.168.1.2")
        / UDP(sport=40000, dport=53) / Raw(bytes.fromhex("1234010000010000000000000378797a00000100"
                                                         "01"))
    )

    view = editor.dissect(frame)
    outcome = editor.apply(frame, [_change("ipv4", "ttl", 64)])

    assert [h.key for h in view.layers[3].headers] == ["payload"]
    assert outcome.data == frame


# --- Fidelidad con una captura real ---------------------------------------

CAPTURE = Path(__file__).parent / "data" / "captura_gns3.pcap"


@pytest.mark.skipif(not CAPTURE.exists(), reason="falta tests/data/captura_gns3.pcap")
def test_every_packet_of_the_real_capture_survives_an_identity_edit() -> None:
    checked = {"arp": 0, "ip": 0}
    for packet in rdpcap(str(CAPTURE)):
        raw = bytes(packet)
        if packet.haslayer(ARP):
            change, kind = _change("arp", "op", packet[ARP].op), "arp"
        else:
            change, kind = _change("ipv4", "ttl", packet[IP].ttl), "ip"

        outcome = editor.apply(raw, [change])

        assert outcome.data == raw
        checked[kind] += 1
    assert checked["arp"] > 0 and checked["ip"] > 0
