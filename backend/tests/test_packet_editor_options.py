"""Pruebas de las opciones de IPv4 y TCP, editadas sobre sus bytes."""

import pytest
from scapy.layers.inet import IP, TCP, IPOption_Router_Alert
from scapy.layers.l2 import Ether
from scapy.packet import Raw

from app.services.packet_editor import FieldChange, PacketEditor, Severity
from app.services.packet_editor.messages import internet_checksum
from app.services.packet_editor.model import FieldMode, PacketView

editor = PacketEditor()

# Tramas reales de las capturas de GNS3.
# SYN de VPCS: MSS, NOP, NOP, marcas de tiempo, NOP y escala de ventana.
VPCS_SYN = bytes.fromhex(
    "00507966680100507966680008004500003c25970000400641230a0000010a000002"
    "73f70050066612ed00000000a0020b680d490000020405b40101080a6b222597"
    "0000000001030301"
)
# FIN+PSH+ACK de VPCS: NOP, NOP y marcas de tiempo.
VPCS_FIN = bytes.fromhex(
    "005079666801005079666800080045000034259a0000400641280a0000010a000002"
    "73f70050066613262c709b6280190b6870ea00000101080a6b22259700000000"
)
# SYN de un c7200 hacia el puerto de MSDP: solo MSS, con relleno de Ethernet.
ROUTER_SYN = bytes.fromhex(
    "ca0209150000ca0108f80000080045c0002c83770000ff060b920a000c010a000c02"
    "c95b027fdd6f6b68000000006002400017710000020405b40000"
)
TCP_OPTIONS_AT = 14 + 20 + 20


def _change(header: str, field: str, value: object, manual: bool = False) -> FieldChange:
    return FieldChange(header=header, field=field, value=value, manual=manual)


def _headers(view: PacketView) -> dict:
    return {h.key: h for layer in view.layers for h in layer.headers}


def _field(view: PacketView, header: str, key: str):
    return next(f for f in _headers(view)[header].fields if f.key == key)


def _codes(issues, severity: Severity | None = None) -> set[str]:
    return {i.code for i in issues if severity is None or i.severity == severity}


def _tcp_frame(options: bytes, flags: str = "S", payload: bytes = b"") -> bytes:
    """Segmento TCP con las opciones dadas tal cual (sin que Scapy las toque)."""
    header = bytes(
        Ether() / IP(src="10.0.0.1", dst="10.0.0.2") / TCP(sport=1024, dport=80, flags=flags)
    )
    packet = Ether(header)
    tcp = packet[TCP]
    tcp.dataofs = 5 + len(options) // 4
    tcp.add_payload(Raw(options + payload))
    packet[IP].len = packet[IP].chksum = tcp.chksum = None
    return bytes(Ether(bytes(packet)))


def _router_alert_frame(alert: bytes = b"\x94\x04\x00\x00") -> bytes:
    packet = Ether(bytes(
        Ether(dst="01:00:5e:01:01:01")
        / IP(src="10.0.12.1", dst="239.1.1.1", ttl=1, proto=17,
             options=[IPOption_Router_Alert()])
        / Raw(b"abcd")
    ))
    raw = bytearray(bytes(packet))
    raw[34:38] = alert
    raw[24:26] = b"\x00\x00"
    raw[24:26] = internet_checksum(bytes(raw[14:38])).to_bytes(2, "big")
    return bytes(raw)


# --- Vista -------------------------------------------------------------------

def test_real_syn_shows_one_section_per_option() -> None:
    view = editor.dissect(VPCS_SYN)
    headers = _headers(view)
    transport = next(layer for layer in view.layers if layer.name.value == "transport")

    assert [h.key for h in transport.headers] == [
        "tcp", "tcp_opt0", "tcp_opt1", "tcp_opt2", "tcp_opt3", "tcp_opt4", "tcp_opt5",
    ]
    assert headers["tcp_opt0"].label == "Opción 1: Tamaño máximo de segmento (MSS)"
    assert (headers["tcp_opt0"].offset, headers["tcp_opt0"].length) == (TCP_OPTIONS_AT, 4)
    assert (headers["tcp_opt1"].offset, headers["tcp_opt1"].length) == (TCP_OPTIONS_AT + 4, 1)
    assert (headers["tcp_opt3"].offset, headers["tcp_opt3"].length) == (TCP_OPTIONS_AT + 6, 10)
    assert _field(view, "tcp_opt0", "mss").value == 1460
    assert _field(view, "tcp_opt1", "kind").hint == "Sin operación (NOP)"
    assert _field(view, "tcp_opt3", "tsval").value == 1797399959
    assert _field(view, "tcp_opt3", "tsecr").value == 0
    assert _field(view, "tcp_opt5", "shift").value == 1
    assert _field(view, "tcp_opt0", "mss").bits == 16
    assert all(
        f.mode is FieldMode.EDITABLE
        for h in transport.headers if h.key.startswith("tcp_opt") for f in h.fields
    )


def test_ipv4_router_alert_is_a_section_of_the_internet_layer() -> None:
    view = editor.dissect(_router_alert_frame())
    internet = next(layer for layer in view.layers if layer.name.value == "internet")

    assert [h.key for h in internet.headers] == ["ipv4", "ipv4_opt0"]
    option = _headers(view)["ipv4_opt0"]
    assert option.label == "Opción 1: Router Alert"
    assert (option.offset, option.length) == (34, 4)
    assert _field(view, "ipv4_opt0", "alert").value == 0
    assert _field(view, "ipv4_opt0", "alert").hint == "Examinar el paquete"


def test_packet_without_options_has_no_option_sections() -> None:
    keys = _headers(editor.dissect(_tcp_frame(b""))).keys()

    assert not [key for key in keys if "_opt" in key]


@pytest.mark.parametrize("frame", [VPCS_SYN, VPCS_FIN, ROUTER_SYN, _router_alert_frame()],
                         ids=["vpcs_syn", "vpcs_fin", "router_syn", "router_alert"])
def test_real_options_raise_no_warnings(frame: bytes) -> None:
    assert _codes(editor.validate(frame), Severity.WARNING) == set()


def test_sack_blocks_are_decoded() -> None:
    sack = bytes([5, 18]) + (100).to_bytes(4, "big") + (200).to_bytes(4, "big") \
        + (300).to_bytes(4, "big") + (400).to_bytes(4, "big")
    view = editor.dissect(_tcp_frame(b"\x01\x01" + sack, flags="A"))

    assert _field(view, "tcp_opt2", "left0").value == 100
    assert _field(view, "tcp_opt2", "right1").value == 400


# --- Fidelidad -------------------------------------------------------------

def _option_fields(frame: bytes):
    for header in _headers(editor.dissect(frame)).values():
        if "_opt" in header.key:
            for field in header.fields:
                yield header.key, field.key, field.value


@pytest.mark.parametrize("frame", [VPCS_SYN, VPCS_FIN, ROUTER_SYN, _router_alert_frame()],
                         ids=["vpcs_syn", "vpcs_fin", "router_syn", "router_alert"])
def test_rewriting_an_option_with_its_own_value_keeps_the_bytes(frame: bytes) -> None:
    for header, field, value in _option_fields(frame):
        outcome = editor.apply(frame, [_change(header, field, value)])

        assert outcome.data == frame, f"{header}.{field}"


@pytest.mark.parametrize("frame", [VPCS_SYN, ROUTER_SYN], ids=["vpcs_syn", "router_syn"])
def test_editing_another_tcp_field_keeps_the_options(frame: bytes) -> None:
    outcome = editor.apply(frame, [_change("tcp", "window", 1000)])
    before, after = Ether(frame)[TCP], Ether(outcome.data)[TCP]

    assert after.window == 1000
    assert after.dataofs == before.dataofs
    assert bytes(after)[20 : after.dataofs * 4] == bytes(before)[20 : before.dataofs * 4]


# --- Edición ---------------------------------------------------------------

def test_editing_the_mss_changes_only_its_bytes_and_the_checksum() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp_opt0", "mss", 536)])

    assert outcome.result.valid
    changed = [i for i, (a, b) in enumerate(zip(VPCS_SYN, outcome.data)) if a != b]
    assert set(changed) <= {TCP_OPTIONS_AT + 2, TCP_OPTIONS_AT + 3, 14 + 20 + 16, 14 + 20 + 17}
    assert Ether(outcome.data)[TCP].options[0] == ("MSS", 536)
    assert "auto_recalculated" in _codes(outcome.result.issues, Severity.INFO)
    assert _codes(outcome.result.issues, Severity.WARNING) == set()


def test_ipv4_option_edit_recalculates_the_ip_checksum() -> None:
    frame = _router_alert_frame()
    outcome = editor.apply(frame, [_change("ipv4_opt0", "alert", 1)])
    ip = Ether(outcome.data)[IP]

    assert outcome.data[36:38] == b"\x00\x01"
    assert ip.ihl == 6
    assert internet_checksum(outcome.data[14:38]) == 0
    assert "ip_router_alert_value" in _codes(outcome.result.issues)


def test_a_forced_option_length_is_written_and_warned() -> None:
    # Con longitud 6 la MSS abarca los dos NOP que la siguen.
    longer = editor.apply(VPCS_SYN, [_change("tcp_opt0", "length", 6)])
    # Con 40 se sale de la lista de opciones.
    outside = editor.apply(VPCS_SYN, [_change("tcp_opt0", "length", 40)])

    assert longer.result.valid
    assert longer.data[TCP_OPTIONS_AT + 1] == 6
    assert len(longer.data) == len(VPCS_SYN)
    assert "tcp_option_length" in _codes(longer.result.issues)
    assert _headers(longer.result.packet)["tcp_opt0"].length == 6
    assert "tcp_option_truncated" in _codes(outside.result.issues)


def test_a_value_that_does_not_fit_is_an_error() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp_opt5", "shift", 256)])

    assert not outcome.result.valid
    assert outcome.data is None
    assert _codes(outcome.result.issues) == {"invalid_value"}


def test_a_missing_option_section_is_an_error() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp_opt9", "kind", 1)])
    ip_outcome = editor.apply(VPCS_SYN, [_change("ipv4_opt0", "kind", 1)])

    assert _codes(outcome.result.issues) == {"header_missing"}
    assert _codes(ip_outcome.result.issues) == {"header_missing"}


def test_a_manual_data_offset_is_kept() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp", "dataofs", 9, manual=True)])

    assert outcome.result.valid
    assert outcome.data[14 + 20 + 12] >> 4 == 9


def test_options_survive_an_msdp_edit() -> None:
    keepalive = _tcp_frame(b"\x01\x01\x08\x0a" + bytes(8), flags="PA", payload=b"\x04\x00\x03")
    packet = Ether(keepalive)
    packet[TCP].dport = 639
    packet[TCP].chksum = None
    frame = bytes(Ether(bytes(packet)))

    outcome = editor.apply(frame, [_change("msdp_tlv0", "length", 4, manual=True)])

    assert outcome.result.valid
    assert outcome.data[TCP_OPTIONS_AT : TCP_OPTIONS_AT + 12] == frame[TCP_OPTIONS_AT : TCP_OPTIONS_AT + 12]
    assert outcome.data[-3:] == b"\x04\x00\x04"


# --- Reglas -----------------------------------------------------------------

def test_syn_only_options_outside_a_syn() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp", "flags", ["ACK"])])

    warnings = [i for i in outcome.result.issues if i.code == "tcp_option_needs_syn"]
    assert {i.header for i in warnings} == {"tcp_opt0", "tcp_opt5"}  # MSS y escala


def test_window_shift_above_14() -> None:
    outcome = editor.apply(VPCS_SYN, [_change("tcp_opt5", "shift", 15)])

    assert "tcp_wscale_too_big" in _codes(outcome.result.issues)


def test_unknown_option_is_shown_as_hex() -> None:
    view = editor.dissect(_tcp_frame(bytes([99, 4, 0xAB, 0xCD])))

    assert _field(view, "tcp_opt0", "value").value == "abcd"
    assert "tcp_unknown_option" in _codes(editor.validate(_tcp_frame(bytes([99, 4, 0xAB, 0xCD]))))


def test_known_option_with_another_length() -> None:
    frame = _tcp_frame(bytes([2, 3, 5]) + b"\x00")  # MSS de 3 bytes y EOL

    assert _field(editor.dissect(frame), "tcp_opt0", "value").value == "05"
    assert "tcp_option_length" in _codes(editor.validate(frame))


def test_padding_after_end_of_list() -> None:
    clean = _tcp_frame(b"\x01\x00\x00\x00")
    dirty = _tcp_frame(b"\x01\x00\x07\x00")

    assert _headers(editor.dissect(clean))["tcp_opt_pad"].length == 2
    assert "tcp_option_padding" not in _codes(editor.validate(clean))
    assert "tcp_option_padding" in _codes(editor.validate(dirty))


@pytest.mark.parametrize("options", [b"\x08\x00\x00\x00", b"\x08\x01\x00\x00", b"\x01\x01\x01\x08"],
                         ids=["length_0", "length_1", "no_length_byte"])
def test_malformed_options_do_not_hang_and_are_warned(options: bytes) -> None:
    frame = _tcp_frame(options, flags="A")

    view = editor.dissect(frame)
    assert any(key.startswith("tcp_opt") for key in _headers(view))
    assert "tcp_option_truncated" in _codes(editor.validate(frame))


# --- Agregar y quitar -------------------------------------------------------

def _add(key: str, kind: int) -> FieldChange:
    return FieldChange(header=key, value=kind, action="add")


def _remove(key: str) -> FieldChange:
    return FieldChange(header=key, action="remove")


def _option_keys(view: PacketView, layer: str = "transport") -> list[str]:
    headers = next(item for item in view.layers if item.name.value == layer).headers
    return [h.key for h in headers if "_opt" in h.key or "_new" in h.key]


def test_owner_headers_offer_their_catalog_and_options_are_removable() -> None:
    view = editor.dissect(VPCS_SYN)
    headers = _headers(view)

    # el SYN ya trae MSS, NOP, marcas de tiempo y escala de ventana: no se ofrecen
    assert [c.kind for c in headers["tcp"].addable] == [4, 5]
    assert headers["tcp"].addable[0].label == "SACK permitido"
    assert [c.kind for c in headers["ipv4"].addable] == [1, 148]
    bare = _headers(editor.dissect(_tcp_frame(b"")))["tcp"]
    assert [c.kind for c in bare.addable] == [1, 2, 3, 4, 5, 8]
    assert bare.addable[1].label == "Tamaño máximo de segmento (MSS)"
    assert all(headers[f"tcp_opt{i}"].removable for i in range(6))
    # None: el encabezado no tiene lista de opciones (no es «ya no queda ninguna»)
    assert headers["ethernet"].addable is None and not headers["tcp"].removable


def test_removing_an_option_keeps_the_keys_of_the_others() -> None:
    # quitar las marcas de tiempo (10 bytes): quedan 10 bytes → EOL y relleno a 12
    outcome = editor.apply(VPCS_SYN, [_remove("tcp_opt3")])
    tcp = Ether(outcome.data)[TCP]
    headers = _headers(outcome.result.packet)

    assert outcome.result.valid
    assert tcp.dataofs == 8
    assert bytes(tcp)[20:32] == bytes.fromhex("020405b40101010303010000")
    assert _option_keys(outcome.result.packet) == [
        "tcp_opt0", "tcp_opt1", "tcp_opt2", "tcp_opt4", "tcp_opt5", "tcp_opt_end", "tcp_opt_pad",
    ]
    assert headers["tcp_opt5"].label == "Opción 5: Escala de ventana"
    assert not headers["tcp_opt_end"].removable and not headers["tcp_opt_pad"].removable
    assert Ether(outcome.data)[IP].len == len(outcome.data) - 14
    assert {"auto_recalculated"} <= _codes(outcome.result.issues, Severity.INFO)


def test_adding_an_option_appends_it_with_its_default_value() -> None:
    frame = _tcp_frame(b"")
    outcome = editor.apply(frame, [_add("tcp_new0", 2), _add("tcp_new1", 4)])
    tcp = Ether(outcome.data)[TCP]

    assert outcome.result.valid
    assert bytes(tcp)[20:28] == bytes.fromhex("020405b404020000")
    assert tcp.dataofs == 7
    assert _option_keys(outcome.result.packet) == ["tcp_new0", "tcp_new1", "tcp_opt_end", "tcp_opt_pad"]
    assert _field(outcome.result.packet, "tcp_new0", "mss").value == 1460
    assert _codes(outcome.result.issues, Severity.WARNING) == set()


def test_fields_of_an_added_option_are_edited_by_its_key() -> None:
    outcome = editor.apply(VPCS_SYN, [
        _remove("tcp_opt3"), _add("tcp_new0", 8),
        _change("tcp_new0", "tsval", 7), _change("tcp_opt5", "shift", 2),
    ])

    assert outcome.result.valid
    assert _field(outcome.result.packet, "tcp_new0", "tsval").value == 7
    assert _field(outcome.result.packet, "tcp_opt5", "shift").value == 2
    assert Ether(outcome.data)[TCP].options[-1] == ("Timestamp", (7, 0))


def test_adding_router_alert_to_ipv4() -> None:
    frame = _tcp_frame(b"")
    outcome = editor.apply(frame, [_add("ipv4_new0", 148)])
    ip = Ether(outcome.data)[IP]

    assert outcome.result.valid
    assert ip.ihl == 6
    assert outcome.data[34:38] == b"\x94\x04\x00\x00"
    assert internet_checksum(outcome.data[14:38]) == 0
    assert _option_keys(outcome.result.packet, "internet") == ["ipv4_new0"]


def test_removing_every_option_leaves_a_bare_header() -> None:
    frame = _router_alert_frame()
    outcome = editor.apply(frame, [_remove("ipv4_opt0")])

    assert outcome.result.valid
    assert Ether(outcome.data)[IP].ihl == 5
    assert len(outcome.data) == len(frame) - 4
    assert _option_keys(outcome.result.packet, "internet") == []


def test_tcp_options_cannot_pass_40_bytes() -> None:
    adds = [_add(f"tcp_new{i}", 1) for i in range(21)]  # 20 + 21 bytes
    outcome = editor.apply(VPCS_SYN, adds)

    assert not outcome.result.valid
    assert _codes(outcome.result.issues) == {"options_too_long"}


@pytest.mark.parametrize(("change", "code"), [
    (_add("tcp_new0", 99), "option_not_addable"),
    (_add("tcp_new0", "MSS"), "option_not_addable"),
    (_add("ipv4_new0", 2), "option_not_addable"),
    (_remove("tcp_opt9"), "header_missing"),
    (_remove("tcp_new0"), "header_missing"),
    (_remove("udp_opt0"), "unknown_header"),
    (_change("tcp_new0", "mss", 1), "header_missing"),
])
def test_invalid_structure_changes(change: FieldChange, code: str) -> None:
    outcome = editor.apply(VPCS_SYN, [change])

    assert not outcome.result.valid
    assert _codes(outcome.result.issues) == {code}


def test_duplicate_added_keys_are_an_error() -> None:
    outcome = editor.apply(VPCS_SYN, [_add("tcp_new0", 1), _add("tcp_new0", 1)])

    assert _codes(outcome.result.issues) == {"duplicate_option"}


def test_end_of_list_cannot_be_removed() -> None:
    frame = _tcp_frame(b"\x01\x00\x00\x00")

    outcome = editor.apply(frame, [_remove("tcp_opt1")])

    assert _codes(outcome.result.issues) == {"option_not_removable"}


def test_malformed_list_cannot_be_restructured() -> None:
    frame = _tcp_frame(b"\x08\x00\x00\x00", flags="A")

    outcome = editor.apply(frame, [_add("tcp_new0", 1)])

    assert _codes(outcome.result.issues) == {"options_malformed"}


def test_removing_a_syn_only_option_after_the_syn_clears_its_warning() -> None:
    outcome = editor.apply(VPCS_SYN, [
        _change("tcp", "flags", ["ACK"]), _remove("tcp_opt0"), _remove("tcp_opt5"),
    ])

    assert "tcp_option_needs_syn" not in _codes(outcome.result.issues)
    assert {i.header for i in outcome.result.issues} <= set(_headers(outcome.result.packet))


def test_the_catalog_follows_the_preview() -> None:
    removed = editor.apply(VPCS_SYN, [_remove("tcp_opt3")])
    added = editor.apply(_tcp_frame(b""), [_add("tcp_new0", 2), _add("tcp_new1", 1)])

    assert 8 in [c.kind for c in _headers(removed.result.packet)["tcp"].addable]
    # NOP tampoco se vuelve a ofrecer una vez agregada
    assert [c.kind for c in _headers(added.result.packet)["tcp"].addable] == [3, 4, 5, 8]


def test_the_catalog_is_empty_once_every_option_was_added() -> None:
    catalog = [1, 2, 3, 4, 5, 8]
    changes = [_add(f"tcp_new{i}", kind) for i, kind in enumerate(catalog)]
    full = editor.apply(_tcp_frame(b""), changes)
    one_left = editor.apply(_tcp_frame(b""), changes[:-1])

    assert full.result.valid
    assert _headers(full.result.packet)["tcp"].addable == []
    # al quitar una opción agregada, vuelve al catálogo
    assert [c.kind for c in _headers(one_left.result.packet)["tcp"].addable] == [8]


def test_an_option_already_in_the_list_cannot_be_added_again() -> None:
    repeated = editor.apply(VPCS_SYN, [_add("tcp_new0", 2)])
    twice = editor.apply(_tcp_frame(b""), [_add("tcp_new0", 8), _add("tcp_new1", 8)])
    replaced = editor.apply(VPCS_SYN, [_remove("tcp_opt0"), _add("tcp_new0", 2)])
    nops = editor.apply(VPCS_SYN, [_add("tcp_new0", 1), _add("tcp_new1", 1)])

    assert _codes(repeated.result.issues) == {"option_repeated"}
    assert repeated.result.issues[0].header == "tcp_new0"
    assert _codes(twice.result.issues) == {"option_repeated"}
    assert replaced.result.valid  # quitar y volver a agregar sí se puede
    assert nops.result.valid  # NOP es relleno: puede repetirse


def test_a_repeated_option_is_a_warning() -> None:
    # p. ej. si el usuario cambia el tipo de una opción a uno que ya está
    issues = editor.validate(_tcp_frame(bytes.fromhex("020405b4020405b4")))

    warnings = [i for i in issues if i.code == "tcp_option_repeated"]
    assert [i.header for i in warnings] == ["tcp_opt1"]


def test_changing_a_kind_into_a_repeated_one_is_warned() -> None:
    # el SYN ya trae una MSS: cambiar a 2 (MSS) el tipo de la escala de
    # ventana deja dos
    outcome = editor.apply(VPCS_SYN, [_change("tcp_opt5", "kind", 2)])

    assert outcome.result.valid
    assert "tcp_option_repeated" in _codes(outcome.result.issues)
