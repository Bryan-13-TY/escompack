"""Pruebas de los mensajes que el motor edita por sus bytes.

IGMP, DVMRP, PIM y MSDP no pasan por las capas de Scapy. Los bytes de
DVMRP, PIM y MSDP de estas pruebas reproducen los que se capturaron en
GNS3 con routers Cisco c7200 (IOS 12.4).
"""

from ipaddress import IPv4Address

import pytest
from scapy.layers.inet import IP, TCP, IPOption_Router_Alert
from scapy.layers.l2 import Ether
from scapy.packet import Raw
from scapy.utils import checksum

from app.services.packet_editor import FieldChange, PacketEditor, Severity
from app.services.packet_editor.model import FieldMode, PacketView

R1_MAC, R2_MAC = "ca:01:08:f8:00:00", "ca:02:09:15:00:00"
editor = PacketEditor()


def _with_checksum(body: str, at: int = 2, span: int | None = None) -> bytes:
    """Bytes de un mensaje con su checksum de Internet (RFC 1071) calculado."""
    data = bytearray(bytes.fromhex(body.replace(" ", "")))
    data[at : at + 2] = b"\x00\x00"
    covered = bytes(data[:span] if span else data)
    data[at : at + 2] = checksum(covered).to_bytes(2, "big")
    return bytes(data)


def _ip_frame(
    body: bytes,
    dst: str = "10.0.12.2",
    ttl: int = 255,
    proto: int = 2,
    options: list | None = None,
    pad: bool = False,
) -> bytes:
    low23 = int(IPv4Address(dst)) & 0x7FFFFF
    mac = (
        "01:00:5e:{:02x}:{:02x}:{:02x}".format(low23 >> 16, (low23 >> 8) & 0xFF, low23 & 0xFF)
        if IPv4Address(dst).is_multicast
        else R2_MAC
    )
    frame = bytes(
        Ether(src=R1_MAC, dst=mac)
        / IP(src="10.0.12.1", dst=dst, ttl=ttl, proto=proto, options=options or [])
        / Raw(body)
    )
    return frame + b"\x00" * (60 - len(frame)) if pad and len(frame) < 60 else frame


# Mensajes reales de ``mrinfo`` (R1 → R2).
ASK_NEIGHBORS2 = _with_checksum("13 05 0000 00 0a 04 0c")
NEIGHBORS2 = _with_checksum("13 06 0000 00 4a 04 0c 0a000c02 01 00 44 01 0a000c01")
# Hello de PIM de un c7200 con ``query-interval 1``.
PIM_HELLO = _with_checksum(
    "20 00 0000"
    "0001 0002 0003"  # Holdtime = 3
    "0014 0004 11223344"  # Generation ID
    "0013 0004 00000001"  # DR Priority = 1
    "0015 0004 01000000"  # State Refresh Capable
)
MSDP_KEEPALIVE = bytes.fromhex("040003")


def _dvmrp_frame(body: bytes = NEIGHBORS2, **kwargs) -> bytes:
    return _ip_frame(body, **kwargs)


def _pim_frame(body: bytes = PIM_HELLO, **kwargs) -> bytes:
    kwargs = {"dst": "224.0.0.13", "ttl": 1, "proto": 103} | kwargs
    return _ip_frame(body, **kwargs)


def _msdp_frame(
    body: bytes = MSDP_KEEPALIVE, pad: bool = True, sport: int = 51547, dport: int = 639
) -> bytes:
    frame = bytes(
        Ether(src=R1_MAC, dst=R2_MAC)
        / IP(src="10.0.12.1", dst="10.0.12.2", ttl=255)
        / TCP(sport=sport, dport=dport, flags="PA", seq=3715066729, ack=1268501569)
        / Raw(body)
    )
    return frame + b"\x00" * (60 - len(frame)) if pad and len(frame) < 60 else frame


def _igmp_frame(body: bytes, dst: str, ttl: int = 1, **kwargs) -> bytes:
    return _ip_frame(
        body, dst=dst, ttl=ttl, options=[IPOption_Router_Alert()], **kwargs
    )


IGMP_QUERY = _with_checksum("11 32 0000 00000000")
IGMP_REPORT_V2 = _with_checksum("16 00 0000 ef010101")
IGMP_LEAVE = _with_checksum("17 00 0000 ef010101")
IGMP_QUERY_V3 = _with_checksum("11 32 0000 ef010101 0a 7d 0001 0a000c63")
IGMP_REPORT_V3 = _with_checksum(
    "22 00 0000 0000 0001  04 00 0001 ef010101 0a000c63"
)

ALL_FRAMES = {
    "ask_neighbors2": _dvmrp_frame(ASK_NEIGHBORS2),
    "neighbors2": _dvmrp_frame(NEIGHBORS2),
    "pim_hello": _pim_frame(),
    "pim_hello_padded": _pim_frame(pad=True),
    "msdp_keepalive": _msdp_frame(),
    "igmp_query": _igmp_frame(IGMP_QUERY, "224.0.0.1"),
    "igmp_report_v2": _igmp_frame(IGMP_REPORT_V2, "239.1.1.1", pad=True),
    "igmp_leave": _igmp_frame(IGMP_LEAVE, "224.0.0.2"),
    "igmp_query_v3": _igmp_frame(IGMP_QUERY_V3, "224.0.0.1"),
    "igmp_report_v3": _igmp_frame(IGMP_REPORT_V3, "224.0.0.22"),
}


def _change(header: str, field: str, value: object, manual: bool = False) -> FieldChange:
    return FieldChange(header=header, field=field, value=value, manual=manual)


def _header(view: PacketView, key: str):
    for layer in view.layers:
        for header in layer.headers:
            if header.key == key:
                return header
    raise AssertionError(f"{key} no está en la vista")


def _field(view: PacketView, header: str, key: str):
    return next(f for f in _header(view, header).fields if f.key == key)


def _codes(issues, severity: Severity | None = None) -> set[str]:
    return {i.code for i in issues if severity is None or i.severity == severity}


def _payload(frame: bytes) -> bytes:
    """Bytes de la carga de IP (o de TCP) de una trama, sin relleno."""
    ip_len = int.from_bytes(frame[16:18], "big")
    ihl = (frame[14] & 0x0F) * 4
    body = frame[14 + ihl : 14 + ip_len]
    if frame[23] == 6:
        return body[(body[12] >> 4) * 4 :]
    return body


# --- Fidelidad -------------------------------------------------------------

@pytest.mark.parametrize("name", ALL_FRAMES)
def test_untouched_messages_are_consistent(name: str) -> None:
    """Los mensajes reales no producen advertencias de coherencia."""
    issues = editor.validate(ALL_FRAMES[name])

    assert "auto_inconsistent" not in _codes(issues)


@pytest.mark.parametrize("name", ALL_FRAMES)
def test_real_messages_raise_no_warnings(name: str) -> None:
    assert editor.validate(ALL_FRAMES[name]) == []


@pytest.mark.parametrize("name", ALL_FRAMES)
def test_rewriting_a_field_with_its_own_value_keeps_the_bytes(name: str) -> None:
    """Editar sin cambiar nada no altera ni un bit (con o sin relleno)."""
    frame = ALL_FRAMES[name]
    view = editor.dissect(frame)
    message = next(
        h for layer in view.layers for h in layer.headers
        if h.key.split("_")[0] in {"igmp", "dvmrp", "pim", "msdp"}
    )
    field = next(f for f in message.fields if f.mode is FieldMode.EDITABLE)

    outcome = editor.apply(frame, [_change(message.key, field.key, field.value)])

    assert outcome.data == frame


# --- DVMRP -----------------------------------------------------------------

def test_dvmrp_neighbors2_is_shown_field_by_field() -> None:
    view = editor.dissect(_dvmrp_frame())

    assert _field(view, "dvmrp", "code").value == 6
    assert _field(view, "dvmrp", "code").hint == "Neighbors 2"
    assert _field(view, "dvmrp", "capabilities").value == ["PRUNE", "MTRACE", "A"]
    assert (_field(view, "dvmrp", "minor").value, _field(view, "dvmrp", "major").value) == (4, 12)
    interface = _header(view, "dvmrp_if0")
    assert {f.key: f.value for f in interface.fields} == {
        "local": "10.0.12.2", "metric": 1, "threshold": 0,
        "flags": ["PIM", "QUERIER"], "count": 1, "nbr0": "10.0.12.1",
    }


def test_dvmrp_message_offsets_are_absolute() -> None:
    frame = _dvmrp_frame()
    view = editor.dissect(frame)
    header, interface = _header(view, "dvmrp"), _header(view, "dvmrp_if0")

    assert frame[header.offset : header.offset + header.length] == NEIGHBORS2[:8]
    assert frame[interface.offset : interface.offset + interface.length] == NEIGHBORS2[8:]


def test_ask_neighbors2_has_only_the_header() -> None:
    view = editor.dissect(_dvmrp_frame(ASK_NEIGHBORS2))

    assert _field(view, "dvmrp", "code").hint == "Ask Neighbors 2"
    assert all(not h.key.startswith("dvmrp_") for l in view.layers for h in l.headers)


def test_editing_a_dvmrp_field_recalculates_only_its_checksum() -> None:
    frame = _dvmrp_frame()

    outcome = editor.apply(frame, [_change("dvmrp_if0", "metric", 7)])

    assert outcome.result.valid
    new = _payload(outcome.data)
    assert new[12] == 7  # métrica: 8 de cabecera + 4 de la IP local
    assert checksum(new) == 0  # el checksum del mensaje vuelve a cuadrar
    assert len(outcome.data) == len(frame)
    assert {i.code for i in outcome.result.issues if i.severity is Severity.INFO} == {
        "auto_recalculated"
    }
    # solo cambian la métrica y (parte de) el checksum del mensaje
    changed = {i - 34 for i in range(34, len(frame)) if outcome.data[i] != frame[i]}
    assert 12 in changed and changed <= {2, 3, 12}


def test_forcing_the_dvmrp_checksum_is_allowed_and_flagged() -> None:
    outcome = editor.apply(_dvmrp_frame(), [_change("dvmrp", "chksum", 0x1234, manual=True)])

    assert outcome.result.valid
    assert _payload(outcome.data)[2:4] == b"\x12\x34"
    assert "auto_inconsistent" in _codes(outcome.result.issues, Severity.WARNING)
    assert not _field(outcome.result.packet, "dvmrp", "chksum").consistent


def test_dvmrp_checksum_needs_manual_mode() -> None:
    outcome = editor.apply(_dvmrp_frame(), [_change("dvmrp", "chksum", 1)])

    assert not outcome.result.valid
    assert outcome.result.issues[0].code == "auto_requires_manual"


def test_dvmrp_neighbor_address_and_flags_are_editable() -> None:
    outcome = editor.apply(
        _dvmrp_frame(),
        [_change("dvmrp_if0", "nbr0", "10.0.12.9"),
         _change("dvmrp_if0", "flags", ["TUNNEL", "LEAF"]),
         _change("dvmrp", "capabilities", ["PRUNE"])],
    )

    body = _payload(outcome.data)
    assert body[5] == 0x02 and body[8 + 6] == 0x81
    assert body[-4:] == bytes([10, 0, 12, 9])
    assert checksum(body) == 0


def test_dvmrp_neighbor_count_larger_than_data_warns() -> None:
    outcome = editor.apply(_dvmrp_frame(), [_change("dvmrp_if0", "count", 3)])

    assert outcome.result.valid
    assert "dvmrp_neighbors_truncated" in _codes(outcome.result.issues)


def test_dvmrp_unknown_code_and_multicast_destination_warn() -> None:
    unknown = editor.apply(_dvmrp_frame(), [_change("dvmrp", "code", 99)])
    multicast = editor.apply(_dvmrp_frame(), [_change("ipv4", "dst", "224.0.0.5")])

    assert "dvmrp_unknown_code" in _codes(unknown.result.issues)
    assert "dvmrp_dst_multicast" in _codes(multicast.result.issues)


def test_dvmrp_code_without_a_known_format_is_shown_as_bytes() -> None:
    body = _with_checksum("13 07 0000 00000000 0a000c01 efffffff 00000e10")
    view = editor.dissect(_dvmrp_frame(body, dst="224.0.1.4"))

    assert _field(view, "dvmrp", "word").value == "00000000"
    assert _field(view, "dvmrp_data", "data").value == "0a000c01efffffff00000e10"


def test_dvmrp_hex_tail_can_change_size() -> None:
    body = _with_checksum("13 07 0000 00000000 0a000c01")
    frame = _dvmrp_frame(body, dst="224.0.1.4")

    outcome = editor.apply(frame, [_change("dvmrp_data", "data", "0a000c01 0a000c02")])

    assert len(outcome.data) == len(frame) + 4
    assert checksum(_payload(outcome.data)) == 0
    ip = Ether(outcome.data)[IP]
    assert ip.len == 20 + 16  # la longitud total de IP se recalculó


def test_fixed_size_hex_field_rejects_a_different_length() -> None:
    body = _with_checksum("13 07 0000 00000000")
    outcome = editor.apply(_dvmrp_frame(body), [_change("dvmrp", "word", "0000")])

    assert not outcome.result.valid
    assert outcome.result.issues[0].code == "invalid_value"
    assert outcome.data is None


# --- PIM -------------------------------------------------------------------

def test_pim_hello_options_are_decoded() -> None:
    view = editor.dissect(_pim_frame())

    assert (_field(view, "pim", "version").value, _field(view, "pim", "type").value) == (2, 0)
    assert _field(view, "pim", "type").hint == "Hello"
    assert _field(view, "pim_opt0", "holdtime").value == 3
    assert _field(view, "pim_opt1", "genid").value == 0x11223344
    assert _field(view, "pim_opt2", "priority").value == 1
    assert _field(view, "pim_opt3", "sr_version").value == 1
    assert _field(view, "pim_opt3", "opt_type").hint == "State Refresh Capable"


def test_pim_sub_byte_fields_do_not_disturb_each_other() -> None:
    frame = _pim_frame()

    outcome = editor.apply(frame, [_change("pim", "version", 3)])

    assert _payload(outcome.data)[0] == 0x30
    assert "pim_version" in _codes(outcome.result.issues)


def test_editing_holdtime_recalculates_the_pim_checksum() -> None:
    outcome = editor.apply(_pim_frame(), [_change("pim_opt0", "holdtime", 105)])

    body = _payload(outcome.data)
    assert body[8:10] == (105).to_bytes(2, "big")
    assert checksum(body) == 0
    assert _codes(outcome.result.issues, Severity.WARNING) == set()


def test_pim_hello_to_the_wrong_destination_warns() -> None:
    outcome = editor.apply(_pim_frame(), [_change("ipv4", "dst", "10.0.12.2")])

    assert "pim_hello_dst" in _codes(outcome.result.issues)


def test_pim_option_with_a_wrong_length_is_shown_as_bytes_and_warned() -> None:
    body = _with_checksum("20 00 0000 0013 0002 0001")
    outcome = editor.apply(_pim_frame(body), [])

    view = outcome.result.packet or editor.dissect(_pim_frame(body))
    assert _field(view, "pim_opt0", "value").value == "0001"
    assert "pim_option_length" in _codes(editor.validate(_pim_frame(body)))


def test_pim_register_checksum_covers_only_the_header() -> None:
    body = _with_checksum("21 00 0000 00000000 deadbeefdeadbeef", span=8)
    frame = _pim_frame(body, dst="10.0.12.2")
    assert "auto_inconsistent" not in _codes(editor.validate(frame))

    outcome = editor.apply(frame, [_change("pim_data", "data", "00000000 cafecafe")])

    assert _payload(outcome.data)[2:4] == body[2:4]  # los datos no entran al checksum


def test_pim_message_without_known_body_is_shown_as_bytes() -> None:
    body = _with_checksum("23 00 0000 0102030405060708")
    view = editor.dissect(_pim_frame(body))

    assert _field(view, "pim", "type").value == 3
    assert _field(view, "pim_data", "data").value == "0102030405060708"


# --- MSDP ------------------------------------------------------------------

def test_msdp_keepalive_ignores_the_ethernet_padding() -> None:
    frame = _msdp_frame()
    assert len(frame) == 60

    view = editor.dissect(frame)

    assert _field(view, "msdp_tlv0", "type").hint == "Keepalive"
    assert _field(view, "msdp_tlv0", "length").value == 3
    assert not any(h.key == "msdp_data" for l in view.layers for h in l.headers)
    assert not any(h.key == "payload" for l in view.layers for h in l.headers)
    assert not editor.validate(frame)


def test_msdp_is_in_the_application_layer_and_tcp_in_transport() -> None:
    view = editor.dissect(_msdp_frame())
    names = {l.name.value: [h.key for h in l.headers] for l in view.layers}

    assert names["transport"] == ["tcp"]
    assert names["application"] == ["msdp_tlv0"]


def test_msdp_tcp_without_data_has_no_msdp_headers() -> None:
    frame = bytes(
        Ether(src=R1_MAC, dst=R2_MAC)
        / IP(src="10.0.12.1", dst="10.0.12.2")
        / TCP(sport=51547, dport=639, flags="S")
    )
    view = editor.dissect(frame)

    assert [h.key for l in view.layers for h in l.headers if l.name.value == "application"] == [
        "payload"
    ]


def test_msdp_segment_with_two_tlvs() -> None:
    body = MSDP_KEEPALIVE + MSDP_KEEPALIVE
    view = editor.dissect(_msdp_frame(body))

    assert [h.key for l in view.layers for h in l.headers if h.key.startswith("msdp")] == [
        "msdp_tlv0", "msdp_tlv1"
    ]


def test_editing_msdp_recalculates_the_tcp_checksum() -> None:
    frame = _msdp_frame(pad=False)

    outcome = editor.apply(frame, [_change("msdp_tlv0", "length", 3), _change("msdp_tlv0", "type", 5)])

    assert outcome.result.valid
    parsed = Ether(outcome.data)
    reference = Ether(outcome.data)
    reference[TCP].chksum = None
    reference[IP].chksum = None
    assert parsed[TCP].chksum == Ether(bytes(reference))[TCP].chksum
    assert outcome.data[-3] == 5


def test_msdp_keepalive_with_a_wrong_length_warns() -> None:
    outcome = editor.apply(_msdp_frame(), [_change("msdp_tlv0", "length", 7)])

    assert {"msdp_keepalive_length", "msdp_tlv_truncated"} <= _codes(outcome.result.issues)


def test_msdp_source_active_entries() -> None:
    body = bytes.fromhex(
        "01 0014 01 0a000c01  000000 20 ef010101 0a000c63".replace(" ", "")
    )
    frame = _msdp_frame(body, pad=False)
    view = editor.dissect(frame)

    assert _field(view, "msdp_tlv0", "count").value == 1
    assert _field(view, "msdp_tlv0", "rp").value == "10.0.12.1"
    entry = _header(view, "msdp_tlv0_e0")
    assert {f.key: f.value for f in entry.fields} == {
        "reserved": 0, "prefix": 32, "group": "239.1.1.1", "source": "10.0.12.99",
    }
    assert not _codes(editor.validate(frame))
    outcome = editor.apply(frame, [_change("msdp_tlv0_e0", "group", "10.0.0.1")])
    assert "msdp_sa_group_not_multicast" in _codes(outcome.result.issues)
    assert outcome.data[-8:-4] == bytes([10, 0, 0, 1])


def test_msdp_source_active_count_mismatch_warns() -> None:
    body = bytes.fromhex("01 0014 03 0a000c01 000000 20 ef010101 0a000c63".replace(" ", ""))

    assert "msdp_sa_count_mismatch" in _codes(editor.validate(_msdp_frame(body, pad=False)))


def test_msdp_notification_fields() -> None:
    body = bytes.fromhex("05 0007 83 01 abcd")
    view = editor.dissect(_msdp_frame(body, pad=False))

    assert _field(view, "msdp_tlv0", "o_bit").value == 1
    assert _field(view, "msdp_tlv0", "error").value == 3
    assert _field(view, "msdp_tlv0", "subcode").value == 1
    assert _field(view, "msdp_tlv0", "value").value == "abcd"


def test_payload_of_a_message_cannot_be_edited_as_plain_data() -> None:
    outcome = editor.apply(_msdp_frame(), [_change("payload", "data", "00")])

    assert not outcome.result.valid
    assert outcome.result.issues[0].code == "payload_is_message"


# --- IGMP ------------------------------------------------------------------

def test_igmp_v2_query_and_report() -> None:
    query = editor.dissect(_igmp_frame(IGMP_QUERY, "224.0.0.1"))
    report = editor.dissect(_igmp_frame(IGMP_REPORT_V2, "239.1.1.1"))

    assert _field(query, "igmp", "type").hint == "Membership Query"
    assert _field(query, "igmp", "max_resp").value == 50
    assert _field(query, "igmp", "group").value == "0.0.0.0"
    assert _field(report, "igmp", "type").hint == "Membership Report v2"
    assert _field(report, "igmp", "group").value == "239.1.1.1"


def test_igmp_keeps_the_ip_router_alert_option_untouched() -> None:
    frame = _igmp_frame(IGMP_REPORT_V2, "239.1.1.1")

    outcome = editor.apply(frame, [_change("igmp", "group", "239.2.2.2")])

    assert outcome.data[14 + 20 : 14 + 24] == bytes.fromhex("94040000")
    assert Ether(outcome.data)[IP].ihl == 6
    assert checksum(_payload(outcome.data)) == 0
    assert "igmp_dst_mismatch" in _codes(outcome.result.issues)  # el destino ya no es el grupo


def test_igmp_rules() -> None:
    outcome = editor.apply(
        _igmp_frame(IGMP_REPORT_V2, "239.1.1.1"),
        [_change("igmp", "group", "10.1.1.1"), _change("ipv4", "ttl", 64)],
    )

    assert {"igmp_group_not_multicast", "igmp_ttl_not_one"} <= _codes(outcome.result.issues)


def test_igmp_leave_is_sent_to_all_routers() -> None:
    assert "igmp_dst_mismatch" not in _codes(editor.validate(_igmp_frame(IGMP_LEAVE, "224.0.0.2")))
    assert "igmp_dst_mismatch" in _codes(editor.validate(_igmp_frame(IGMP_LEAVE, "239.1.1.1")))


def test_igmp_v3_query_has_its_extra_fields_and_sources() -> None:
    view = editor.dissect(_igmp_frame(IGMP_QUERY_V3, "224.0.0.1"))

    assert _field(view, "igmp", "qrv").value == 2
    assert _field(view, "igmp", "s").value == 1
    assert _field(view, "igmp", "qqic").value == 125
    assert _field(view, "igmp_sources", "src0").value == "10.0.12.99"


def test_igmp_v3_report_records() -> None:
    frame = _igmp_frame(IGMP_REPORT_V3, "224.0.0.22")
    view = editor.dissect(frame)

    assert _field(view, "igmp", "nrec").value == 1
    assert _field(view, "igmp_rec0", "rtype").hint == "CHANGE_TO_EXCLUDE_MODE"
    assert _field(view, "igmp_rec0", "group").value == "239.1.1.1"
    assert _field(view, "igmp_rec0", "src0").value == "10.0.12.99"
    assert not editor.validate(frame)


def test_igmp_does_not_claim_dvmrp_and_the_reverse() -> None:
    igmp = {h.key for l in editor.dissect(_igmp_frame(IGMP_QUERY, "224.0.0.1")).layers for h in l.headers}
    dvmrp = {h.key for l in editor.dissect(_dvmrp_frame()).layers for h in l.headers}

    assert "igmp" in igmp and "dvmrp" not in igmp
    assert "dvmrp" in dvmrp and "igmp" not in dvmrp


# --- Casos límite ----------------------------------------------------------

def test_message_sections_that_do_not_exist_are_errors() -> None:
    cases = [
        (_change("pim", "type", 1), "header_missing"),  # el paquete no es PIM
        (_change("dvmrp_if9", "metric", 1), "header_missing"),
        (_change("dvmrp_if0", "nada", 1), "unknown_field"),
        (_change("dvmrp_if0", "metric", 999), "invalid_value"),
        (_change("dvmrp_if0", "flags", ["NOPE"]), "invalid_value"),
        (_change("dvmrp_if0", "nbr0", "10.0.0"), "invalid_value"),
        (_change("raro", "x", 1), "unknown_header"),
    ]
    for change, code in cases:
        outcome = editor.apply(_dvmrp_frame(), [change])
        assert outcome.result.issues[0].code == code, change
        assert not outcome.result.valid and outcome.data is None


@pytest.mark.parametrize("size", range(0, 12))
def test_truncated_messages_do_not_break_the_parser(size: int) -> None:
    for build in (_dvmrp_frame, _pim_frame):
        body = (NEIGHBORS2 if build is _dvmrp_frame else PIM_HELLO)[:size]
        if not body:
            continue
        frame = build(body)

        view = editor.dissect(frame)
        editor.validate(frame)

        assert view.layers


def test_tcp_header_is_editable_and_recalculates_its_checksum() -> None:
    frame = _msdp_frame(pad=False)

    outcome = editor.apply(frame, [_change("tcp", "seq", 1000), _change("tcp", "flags", ["ACK"])])

    packet = Ether(outcome.data)
    assert (packet[TCP].seq, int(packet[TCP].flags)) == (1000, 0x10)
    reference = Ether(outcome.data)
    reference[TCP].chksum = None
    assert packet[TCP].chksum == Ether(bytes(reference))[TCP].chksum
    assert _codes(outcome.result.issues, Severity.WARNING) == set()


def test_tcp_rules() -> None:
    outcome = editor.apply(
        _msdp_frame(), [_change("tcp", "flags", ["SYN", "FIN"]), _change("tcp", "sport", 0)]
    )

    assert {"tcp_syn_fin", "tcp_port_zero"} <= _codes(outcome.result.issues)


def test_changing_the_ip_addresses_fixes_the_tcp_checksum() -> None:
    frame = _msdp_frame(pad=False)

    outcome = editor.apply(frame, [_change("ipv4", "src", "10.9.9.9")])

    assert "auto_inconsistent" not in _codes(outcome.result.issues)
    assert outcome.result.valid


@pytest.mark.parametrize("name", ALL_FRAMES)
def test_message_uint_fields_expose_a_width_that_fits_their_value(name: str) -> None:
    view = editor.dissect(ALL_FRAMES[name])

    for layer in view.layers:
        for header in layer.headers:
            for field in header.fields:
                if field.kind == "uint":
                    assert field.bits is not None, f"{header.key}.{field.key}"
                    assert 0 <= field.value < 2 ** field.bits
                else:
                    assert field.bits is None, f"{header.key}.{field.key}"


def test_nibble_fields_of_pim_are_four_bits_wide() -> None:
    view = editor.dissect(_pim_frame())

    assert _field(view, "pim", "version").bits == 4
    assert _field(view, "pim", "type").bits == 4
    assert _field(view, "pim", "chksum").bits == 16
