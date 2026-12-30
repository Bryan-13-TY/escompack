"""Pruebas de la nota de direcciones IP del constructor de topologías."""

from xml.etree import ElementTree

from app.services.topology_builder import analyze
from app.services.topology_builder.note import GAP, TITLE, address_lines, address_note

TEXT = """\
router R1 R2
switch SW1
pc PC1 PC10
R1 f0/0 -- R2 f0/0
R1 f1/0 -- SW1 e0
PC1 -- SW1 e1
PC10 -- SW1 e2
ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24
ip R1 f1/0 192.168.1.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
ip PC10 192.168.1.10/24 gw 192.168.1.254
R1 ospf
R2 ospf
"""


def _topology(text: str = TEXT):
    analysis = analyze(text)
    assert analysis.ok, analysis.issues
    return analysis.topology


def test_lines_are_grouped_by_network_and_aligned() -> None:
    assert address_lines(_topology()) == [
        "",
        "Red 10.0.12.0/24",
        "  R1    f0/0  10.0.12.1",
        "  R2    f0/0  10.0.12.2",
        "",
        "Red 192.168.1.0/24",
        "  R1    f1/0  192.168.1.254",
        "  PC1   e0    192.168.1.1    gw 192.168.1.254",
        "  PC10  e0    192.168.1.10   gw 192.168.1.254",
    ]


def test_note_is_a_gns3_text_drawing() -> None:
    note = address_note(_topology())
    assert note is not None

    svg = ElementTree.fromstring(note.svg)
    text = svg.find("text")
    assert svg.tag == "svg"
    assert text is not None
    assert text.get("font-family") == "TypeWriter"
    lines = text.text.split("\n")
    assert lines[0] == TITLE
    assert lines[1:4] == ["", "Red 10.0.12.0/24", "  R1    f0/0  10.0.12.1"]
    assert len(lines) == 10
    assert int(svg.get("height")) == 16 * 10


def test_note_sits_right_of_the_drawing_at_the_top() -> None:
    topology = _topology()
    note = address_note(topology)
    assert note is not None

    devices = topology.devices.values()
    assert note.x == max(device.x for device in devices) + GAP
    assert note.y == min(device.y for device in devices)


def test_no_addresses_no_note() -> None:
    assert address_note(_topology("pc PC1 PC2\nPC1 -- PC2\n")) is None


def test_text_is_escaped_for_xml() -> None:
    note = address_note(_topology('topologia "A & B"\npc PC1\nip PC1 10.0.0.1/24\n'))
    assert note is not None
    ElementTree.fromstring(note.svg)  # no falla: el SVG es XML válido
