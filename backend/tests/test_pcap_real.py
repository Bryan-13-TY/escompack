"""Prueba del lector incremental con una captura real de GNS3."""

from pathlib import Path

import pytest
from scapy.utils import RawPcapReader

from app.services import PcapStreamParser

CAPTURE = Path(__file__).parent / "data" / "captura_gns3.pcap"
ETHERNET = 1


def _read_with_scapy(path: Path) -> list[bytes]:
    """Devuelve los bytes crudos de cada paquete según Scapy."""
    with RawPcapReader(str(path)) as reader:
        return [data for data, _ in reader]


@pytest.mark.skipif(not CAPTURE.exists(), reason="Falta la captura de referencia.")
@pytest.mark.parametrize("chunk_size", [1, 7, 100, 4096])
def test_real_capture(chunk_size: int) -> None:
    content = CAPTURE.read_bytes()
    parser = PcapStreamParser()
    packets = []
    for start in range(0, len(content), chunk_size):
        packets += parser.feed(content[start : start + chunk_size])

    assert [packet.data for packet in packets] == _read_with_scapy(CAPTURE)
    assert parser.header.link_type == ETHERNET
