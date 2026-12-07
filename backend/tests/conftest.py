"""Fixures compartidas por las pruebas."""

import struct
from collections.abc import Callable

import pytest
from scapy.packet import Packet


@pytest.fixture
def anyio_backend() -> str:
    """Limpia las pruebas asíncronas a asyncio."""
    return "asyncio"


@pytest.fixture
def build_pcap() -> Callable[[list[Packet]], bytes]:
    """Devuelve una funcion que serializa paquetes en un PCAP completo."""

    def _build(packets: list[Packet]) -> bytes:
        stream = b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)
        for index, packet in enumerate(packets):
            data = bytes(packet)
            header = struct.pack("<IIII", 1_700_000_000 + index, 0, len(data), len(data))
            stream += header + data
        return stream

    return _build
