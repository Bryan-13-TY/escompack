"""Módulo analizador incremental de flujos PCAP clásicos.

Un flujo PCAP consta de un encabezado global de 24 bytes seguido de
registros. Cada registro lleva un encabezado de 16 bytes con su
longitud, de modo que se puede delimitar cada paquete sin conocer el
final del flujo. Este módulo implementa este análisis como una
máquina de estados con búfer de acumulación (*length-prefixed framing*).
"""

import struct
from dataclasses import dataclass

_GLOBAL_HEADER_SIZE = 24
_RECORD_HEADER_SIZE = 16

_MAGIC_NUMBERS: dict[int, tuple[str, int]] = {
    0xA1B2C3D4: ("<", 1_000),  # little-endian, microsegundos
    0xD4C3B2A1: (">", 1_000),  # big-endian, microsegundos
    0xA1B23C4D: ("<", 1),  # little-endian, nanosegundos
    0x4D3CB2A1: (">", 1),  # big-endian, nanosegundos
}

# Límite defensivo: ningún paquete legítimo supera este tamaño
DEFAULT_MAX_PACKET_LENGTH = 262_144

class PcapFormatError(ValueError):
    """El flujo recibido no cumple el formato PCAP clásico."""


@dataclass(frozen=True, slots=True)
class PcapHeader:
    """Datos del encabezado global del flujo."""

    byte_order: str
    ns_per_tick: int
    snaplen: int
    link_type: int


@dataclass(frozen=True, slots=True)
class RawPacket:
    """Paquete crudo extraído del flujo."""

    timestamp_ns: int
    captured_length: int
    original_length: int
    data: bytes


class PcapStreamParser:
    """Convierte fragmentos de bytes en paquetes completos.
    
    Example::

        parser = PcapStreamParser()
        for chunk in chunks:
            for packet in parser.feed(chunk):
                ...
    """

    def __init__(self, max_packet_length: int = DEFAULT_MAX_PACKET_LENGTH) -> None:
        self._buffer = bytearray()
        self._max_packet_length = max_packet_length
        self._header: PcapHeader | None = None
        self._record: struct.Struct | None = None

    @property
    def has_pending_bytes(self) -> bool:
        """``True`` si quedan bytes de un paquete que no llegó completo."""
        return bool(self._buffer)

    @property
    def header(self) -> PcapHeader | None:
        """Encabezado global, o `None` si aún no se recibe completo."""
        return self._header

    def feed(self, chunk: bytes) -> list[RawPacket]:
        """Agrega bytes al búfer y devuelve los paquetes ya completos."""
        self._buffer.extend(chunk)
        packets: list[RawPacket] = []
        offset = 0

        if self._header is None:
            if len(self._buffer) < _GLOBAL_HEADER_SIZE:
                return packets
            self._header = self._parse_global_header(
                bytes(self._buffer[:_GLOBAL_HEADER_SIZE])
            )
            self._record = struct.Struct(f"{self._header.byte_order}IIII")
            offset = _GLOBAL_HEADER_SIZE

        record = self._record
        ns_per_tick = self._header.ns_per_tick
        total = len(self._buffer)

        while total - offset >= _RECORD_HEADER_SIZE:
            seconds, ticks, captured, original = record.unpack_from(
                self._buffer, offset
            )
            if captured > self._max_packet_length:
                raise PcapFormatError(
                    f"Longitud de paquete inválida: {captured} bytes."
                )
            start = offset + _RECORD_HEADER_SIZE
            end = start + captured
            if end > total:
                break  # El paquete aún no llega completo
            packets.append(
                RawPacket(
                    timestamp_ns=seconds * 1_000_000_000 + ticks * ns_per_tick,
                    captured_length=captured,
                    original_length=original,
                    data=bytes(self._buffer[start:end]),                    
                )
            )
            offset = end

        del self._buffer[:offset]
        return packets

    @staticmethod
    def _parse_global_header(raw: bytes) -> PcapHeader:
        """Interpreta el encabezado global de 24 bytes."""
        magic = int.from_bytes(raw[:4], "little")
        try:
            byte_order, ns_per_tick = _MAGIC_NUMBERS[magic]
        except KeyError:
            raise PcapFormatError(
                f"Número mágico desconocido: {magic:#010x}."
            ) from None
        # Versión mayor/menor, zona horaria, precisión, snaplen y tipo
        _, _, _, _, snaplean, link_type = struct.unpack(
            f"{byte_order}HHiIII", raw[4:]
        )
        return PcapHeader(byte_order, ns_per_tick, snaplean, link_type)
