"""Pruebas del analizador incremental de PCAP."""

import struct

import pytest

from app.services import PcapFormatError, PcapStreamParser

ETHERNET = 1


def _build_stream(payloads: list[bytes], order: str = "<") -> bytes:
    """Construye un flujo PCAP con los payloads indicados."""
    magic = b"\xd4\xc3\xb2\xa1" if order == "<" else b"\xa1\xb2\xc3\xd4"
    stream = magic + struct.pack(f"{order}HHiIII", 2, 4, 0, 0, 65535, ETHERNET)
    for index, payload in enumerate(payloads):
        stream += struct.pack(
            f"{order}IIII", 100 + index, 500, len(payload), len(payload)
        )
        stream += payload
    return stream


@pytest.mark.parametrize("order", ["<", ">"])
def test_flujo_completo(order: str) -> None:
    parser = PcapStreamParser()
    packets = parser.feed(_build_stream([b"abc", b"de"], order))
    assert [p.data for p in packets] == [b"abc", b"de"]
    assert parser.header.link_type == ETHERNET
    assert packets[0].timestamp_ns == 100 * 1_000_000_000 + 500 * 1_000


def test_fragmentación_byte_a_byte() -> None:
    stream = _build_stream([b"uno", b"dos", b"tres"])
    parser = PcapStreamParser()
    packets = []
    for index in range(len(stream)):
        packets += parser.feed(stream[index : index + 1])
    assert [p.data for p in packets] == [b"uno", b"dos", b"tres"]


def test_magico_invalido() -> None:
    with pytest.raises(PcapFormatError):
        PcapStreamParser().feed(b"\x00" * 24)


def test_longitud_excesiva() -> None:
    stream = _build_stream([b"x"])[:24] + struct.pack("<IIII", 0, 0, 10**9, 10**9)
    with pytest.raises(PcapFormatError):
        PcapStreamParser().feed(stream)
