"""Pruebas del motor de edición de paquetes (Ethernet, IPv4, ICMP y datos)."""

from pathlib import Path

import pytest
from scapy.layers.inet import ICMP, IP
from scapy.utils import rdpcap
from scapy.layers.l2 import Ether
from scapy.packet import Raw

from app.services.packet_editor import (
    FieldChange,
    PacketEditor,
    Severity,
)
from app.services.packet_editor.model import FieldMode, PacketView

SRC_MAC, DST_MAC = "00:11:22:33:44:55", "66:77:88:99:aa:bb"


def _echo(payload: bytes = b"hello", **ip_fields: object) -> bytes:
    frame = (
        Ether(src=SRC_MAC, dst=DST_MAC)
        / IP(src="10.0.0.1", dst="10.0.0.2", **ip_fields)
        / ICMP(id=1, seq=2)
        / Raw(payload)
    )
    return bytes(frame)


def _padded_echo() -> bytes:
    """Eco sin datos relleno hasta 60 bytes, como lo manda una tarjeta de red."""
    data = _echo(b"")
    return data + b"\x00" * (60 - len(data))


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


editor = PacketEditor()


def test_view_has_four_layers_in_order() -> None:
    view = editor.dissect(_echo())

    assert [layer.name.value for layer in view.layers] == [
        "link", "internet", "transport", "application",
    ]
    assert [h.key for h in view.layers[0].headers] == ["ethernet"]
    assert [h.key for h in view.layers[1].headers] == ["ipv4", "icmp"]
    assert view.layers[2].headers == []
    assert [h.key for h in view.layers[3].headers] == ["payload"]


def test_view_values_and_offsets() -> None:
    raw = _echo()
    view = editor.dissect(raw)

    assert _field(view, "ethernet", "src").value == SRC_MAC
    assert _field(view, "ipv4", "dst").value == "10.0.0.2"
    assert _field(view, "icmp", "id").value == 1
    assert _field(view, "payload", "data").value == b"hello".hex()
    headers = {h.key: h for layer in view.layers for h in layer.headers}
    assert (headers["ethernet"].offset, headers["ethernet"].length) == (0, 14)
    assert (headers["ipv4"].offset, headers["ipv4"].length) == (14, 20)
    assert (headers["icmp"].offset, headers["icmp"].length) == (34, 8)
    assert view.hex == raw.hex()


def test_automatic_fields_are_marked() -> None:
    view = editor.dissect(_echo())

    assert _field(view, "ipv4", "chksum").mode is FieldMode.AUTO
    assert _field(view, "ipv4", "version").mode is FieldMode.READONLY
    assert _field(view, "ipv4", "ttl").mode is FieldMode.EDITABLE


def test_no_changes_returns_the_original_bytes() -> None:
    raw = _padded_echo()

    outcome = editor.apply(raw, [])

    assert outcome.data == raw
    assert outcome.result.valid


def test_editing_ttl_recalculates_checksum() -> None:
    raw = _echo()

    outcome = editor.apply(raw, [_change("ipv4", "ttl", 5)])

    assert outcome.result.valid
    rebuilt = Ether(outcome.data)
    assert rebuilt[IP].ttl == 5
    assert rebuilt[IP].chksum != Ether(raw)[IP].chksum
    assert "auto_recalculated" in _codes(outcome.result.issues, Severity.INFO)
    assert "auto_inconsistent" not in _codes(outcome.result.issues)


def test_edit_in_inner_layer_updates_outer_bytes() -> None:
    outcome = editor.apply(_echo(), [_change("icmp", "id", 4660)])

    rebuilt = Ether(outcome.data)
    assert rebuilt[ICMP].id == 4660
    assert "icmp" in {i.header for i in outcome.result.issues if i.code == "auto_recalculated"}


def test_changing_payload_updates_lengths_and_checksums() -> None:
    outcome = editor.apply(_echo(), [_change("payload", "data", "aabbccddee ff")])

    rebuilt = Ether(outcome.data)
    assert rebuilt[Raw].load == bytes.fromhex("aabbccddeeff")
    assert rebuilt[IP].len == 20 + 8 + 6
    assert "auto_inconsistent" not in _codes(outcome.result.issues)
    assert _field(outcome.result.packet, "ipv4", "len").value == 34


def test_padding_is_kept_when_size_does_not_change() -> None:
    raw = _padded_echo()

    outcome = editor.apply(raw, [_change("ipv4", "ttl", 7)])

    assert len(outcome.data) == 60
    assert outcome.data[42:] == b"\x00" * 18


def test_padding_is_dropped_when_size_changes() -> None:
    outcome = editor.apply(_padded_echo(), [_change("payload", "data", "0102030405")])

    rebuilt = Ether(outcome.data)
    assert rebuilt[IP].len == 20 + 8 + 5
    assert len(outcome.data) == 14 + 33


def test_payload_can_be_added_to_an_empty_echo() -> None:
    outcome = editor.apply(_echo(b""), [_change("payload", "data", "41424344")])

    assert Ether(outcome.data)[Raw].load == b"ABCD"


@pytest.mark.parametrize(
    ("header", "field", "value"),
    [
        ("ipv4", "src", "300.1.1.1"),
        ("ipv4", "dst", "10.0.0"),
        ("ipv4", "ttl", 256),
        ("ipv4", "ttl", -1),
        ("ipv4", "frag", 8192),
        ("ethernet", "dst", "zz:11:22:33:44:55"),
        ("ipv4", "flags", ["XX"]),
        ("payload", "data", "abc"),
        ("payload", "data", "xyz1"),
        ("icmp", "id", "no-es-un-numero"),
    ],
)
def test_invalid_values_are_errors_and_build_nothing(
    header: str, field: str, value: object
) -> None:
    outcome = editor.apply(_echo(), [_change(header, field, value)])

    assert not outcome.result.valid
    assert outcome.data is None
    assert outcome.result.packet is None
    assert [i.severity for i in outcome.result.issues] == [Severity.ERROR]
    assert outcome.result.issues[0].field == field


def test_automatic_field_requires_manual_mode() -> None:
    outcome = editor.apply(_echo(), [_change("ipv4", "chksum", 1)])

    assert not outcome.result.valid
    assert outcome.result.issues[0].code == "auto_requires_manual"


def test_readonly_unknown_and_unavailable_fields_are_errors() -> None:
    cases = [
        (_change("ipv4", "version", 6), "readonly"),
        (_change("ipv4", "nada", 1), "unknown_field"),
        (_change("dns", "sport", 1), "unknown_header"),
        (_change("udp", "sport", 1), "header_missing"),
        (_change("tcp", "sport", 1), "header_missing"),
    ]
    for change, code in cases:
        outcome = editor.apply(_echo(), [change])
        assert outcome.result.issues[0].code == code


def test_icmp_id_is_unavailable_outside_echo() -> None:
    outcome = editor.apply(
        _echo(), [_change("icmp", "type", 3), _change("icmp", "id", 1)]
    )

    assert not outcome.result.valid
    assert outcome.result.issues[0].code == "field_unavailable"


def test_forcing_a_checksum_is_allowed_but_flagged() -> None:
    outcome = editor.apply(_echo(), [_change("ipv4", "chksum", 0x1234, manual=True)])

    assert outcome.result.valid
    assert Ether(outcome.data)[IP].chksum == 0x1234
    assert "auto_inconsistent" in _codes(outcome.result.issues, Severity.WARNING)
    assert _field(outcome.result.packet, "ipv4", "chksum").consistent is False
    assert "auto_recalculated" not in {
        i.code for i in outcome.result.issues if i.field == "chksum" and i.header == "ipv4"
    }


def test_forcing_the_correct_value_is_consistent() -> None:
    raw = _echo()
    correct = Ether(raw)[IP].chksum

    outcome = editor.apply(raw, [_change("ipv4", "chksum", correct, manual=True)])

    assert "auto_inconsistent" not in _codes(outcome.result.issues)


def test_forced_length_is_flagged() -> None:
    outcome = editor.apply(_echo(), [_change("ipv4", "len", 1000, manual=True)])

    assert Ether(outcome.data)[IP].len == 1000
    assert "auto_inconsistent" in _codes(outcome.result.issues)


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (_change("ipv4", "ttl", 0), "ip_ttl_zero"),
        (_change("ipv4", "src", "224.0.0.5"), "ip_src_not_unicast"),
        (_change("ipv4", "src", "10.0.0.2"), "ip_src_equals_dst"),
        (_change("ipv4", "flags", ["DF", "MF"]), "ip_df_and_mf"),
        (_change("ipv4", "flags", ["RF"]), "ip_reserved_flag"),
        (_change("ethernet", "src", "01:00:5e:00:00:05"), "eth_src_multicast"),
        (_change("icmp", "type", 77), "icmp_unknown_type"),
        (_change("icmp", "code", 9), "icmp_unknown_code"),
        (_change("ipv4", "dst", "224.0.0.13"), "mac_ip_multicast_mismatch"),
        (_change("ethernet", "dst", "01:00:5e:00:00:0d"), "mac_multicast_ip_unicast"),
    ],
)
def test_suspicious_values_are_warnings_not_errors(change: FieldChange, code: str) -> None:
    outcome = editor.apply(_echo(), [change])

    assert outcome.result.valid
    assert code in _codes(outcome.result.issues, Severity.WARNING)


def test_multicast_ip_with_matching_mac_is_fine() -> None:
    outcome = editor.apply(
        _echo(),
        [_change("ipv4", "dst", "224.0.0.13"), _change("ethernet", "dst", "01:00:5e:00:00:0d")],
    )

    assert "mac_ip_multicast_mismatch" not in _codes(outcome.result.issues)


def test_ethertype_can_be_forced() -> None:
    outcome = editor.apply(_echo(), [_change("ethernet", "type", 0x86DD, manual=True)])

    assert outcome.result.valid
    assert Ether(outcome.data).type == 0x86DD
    # Con otro EtherType la carga ya no se interpreta como IPv4.
    assert _field(outcome.result.packet, "ethernet", "type").value == 0x86DD
    assert outcome.result.packet.layers[1].headers == []


def test_changing_icmp_type_keeps_the_packet_buildable() -> None:
    outcome = editor.apply(_echo(), [_change("icmp", "type", 3)])

    assert outcome.result.valid
    assert Ether(outcome.data)[ICMP].type == 3


def test_original_with_bad_checksum_is_reported_without_changes() -> None:
    packet = Ether(_echo())
    packet[IP].chksum = 0xBEEF
    raw = bytes(packet)

    issues = editor.validate(raw)

    assert "auto_inconsistent" in _codes(issues)
    assert editor.dissect(raw).layers[1].headers[0].fields[9].consistent is False


CAPTURE = Path(__file__).parent / "data" / "captura_gns3.pcap"


@pytest.mark.skipif(not CAPTURE.exists(), reason="falta tests/data/captura_gns3.pcap")
def test_rewriting_a_field_with_its_own_value_is_bit_exact() -> None:
    """Fidelidad: reconstruir un paquete real sin cambiarlo da los mismos bytes."""
    checked = 0
    for packet in rdpcap(str(CAPTURE)):
        if not packet.haslayer(IP):
            continue
        raw = bytes(packet)
        same_ttl = _change("ipv4", "ttl", packet[IP].ttl)

        outcome = editor.apply(raw, [same_ttl])

        assert outcome.data == raw
        checked += 1
    assert checked > 0


def test_uint_fields_expose_their_width_in_bits() -> None:
    view = editor.dissect(_echo())

    assert _field(view, "ipv4", "ttl").bits == 8
    assert _field(view, "ipv4", "frag").bits == 13
    assert _field(view, "ipv4", "chksum").bits == 16
    assert _field(view, "icmp", "seq").bits == 16


def test_only_uint_fields_have_a_width() -> None:
    view = editor.dissect(_echo())

    for layer in view.layers:
        for header in layer.headers:
            for field in header.fields:
                if field.kind == "uint":
                    assert field.bits is not None, f"{header.key}.{field.key}"
                    assert 0 <= field.value < 2 ** field.bits
                else:
                    assert field.bits is None, f"{header.key}.{field.key}"


def test_a_value_one_past_the_width_is_an_error() -> None:
    bits = _field(editor.dissect(_echo()), "ipv4", "frag").bits

    too_big = editor.apply(_echo(), [_change("ipv4", "frag", 2 ** bits)])
    largest = editor.apply(_echo(), [_change("ipv4", "frag", 2 ** bits - 1)])

    assert not too_big.result.valid
    assert _codes(too_big.result.issues, Severity.ERROR) == {"invalid_value"}
    assert largest.result.valid
