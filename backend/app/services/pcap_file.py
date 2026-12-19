"""Lectura y escritura de archivos PCAP clásicos completos.

Complementa a :mod:`.pcap_stream` (que lee un flujo por partes): aquí se
lee un archivo entero y se vuelve a escribir sin tocar los bytes de los
paquetes, para que un PCAP derivado conserve las marcas de tiempo y los
paquetes que no se editaron.
"""

import struct
from collections.abc import Sequence
from dataclasses import replace

from .pcap_stream import PcapFormatError, PcapHeader, PcapStreamParser, RawPacket

_MAGIC_MICROSECONDS = 0xA1B2C3D4
_MAGIC_NANOSECONDS = 0xA1B23C4D
_VERSION = (2, 4)
_NS_PER_SECOND = 1_000_000_000


def parse_pcap(data: bytes) -> tuple[PcapHeader, list[RawPacket]]:
    """Lee un PCAP clásico completo.

    :param data: Contenido del archivo.
    :returns: El encabezado global y los paquetes en orden.
    :raises PcapFormatError: Si el archivo no es un PCAP clásico válido o
        está cortado.
    """
    parser = PcapStreamParser()
    packets = parser.feed(data)
    if parser.header is None:
        raise PcapFormatError("El archivo es demasiado corto para ser un PCAP.")
    if parser.has_pending_bytes:
        raise PcapFormatError("El PCAP está cortado: el último paquete está incompleto.")
    return parser.header, packets


def build_pcap(header: PcapHeader, packets: Sequence[RawPacket]) -> bytes:
    """Escribe un PCAP clásico (little-endian) con la precisión del original.

    :param header: Encabezado del PCAP de origen; se conserva el tipo de
        enlace, el ``snaplen`` y la precisión de las marcas de tiempo.
    :param packets: Paquetes ya listos, con sus marcas de tiempo.
    """
    nanoseconds = header.ns_per_tick == 1
    magic = _MAGIC_NANOSECONDS if nanoseconds else _MAGIC_MICROSECONDS
    snaplen = max(header.snaplen, *(p.captured_length for p in packets), 0)
    out = bytearray(struct.pack("<IHHiIII", magic, *_VERSION, 0, 0, snaplen, header.link_type))
    divisor = 1 if nanoseconds else 1_000
    for packet in packets:
        seconds, rest = divmod(packet.timestamp_ns, _NS_PER_SECOND)
        out += struct.pack(
            "<IIII", seconds, rest // divisor, packet.captured_length, packet.original_length
        )
        out += packet.data
    return bytes(out)


def with_data(packet: RawPacket, data: bytes) -> RawPacket:
    """Copia de un paquete con otros bytes y las longitudes ajustadas."""
    return replace(packet, data=data, captured_length=len(data), original_length=len(data))
