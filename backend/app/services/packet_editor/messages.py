"""Mensajes de protocolo editados directamente sobre sus bytes.

Scapy no tiene capas para DVMRP ni MSDP, y al reconstruir IGMP puede
alterar bytes que el usuario no tocó. Por eso estos protocolos no pasan
por las capas de Scapy: el motor los interpreta con un *parser* propio que
describe el mensaje como una lista de :class:`Section` (encabezado, una
opción, un registro…), cada una con sus :class:`Slot` (campos ubicados por
posición en los bytes).

Editar un campo es sobrescribir sus bits en un ``bytearray``; así lo único
que cambia en el paquete es lo que el usuario modificó. Los campos
automáticos (el checksum) se recalculan con el algoritmo de suma en
complemento a uno de la RFC 1071.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from scapy.packet import Packet

from .model import FieldKind, FieldMode, Issue, LayerName
from .values import FieldValueError, format_value, parse_value

CHECKSUM_KEY = "chksum"


def internet_checksum(data: bytes) -> int:
    """Checksum de Internet (suma en complemento a uno de 16 bits, RFC 1071).

    :param data: Bytes sobre los que se calcula, con el campo del checksum
        en cero.
    :returns: El valor de 16 bits que se escribe en el campo.
    """
    if len(data) % 2:
        data += b"\x00"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:  # se pliegan los acarreos sobre los 16 bits bajos
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


@dataclass(frozen=True)
class Slot:
    """Un campo ubicado en los bytes de un mensaje.

    :ivar offset: Posición del primer byte, relativa al inicio del mensaje.
    :ivar size: Bytes que ocupa.
    :ivar mask: Para campos más chicos que un byte: los bits que ocupa
        dentro de los ``size`` bytes (p. ej. ``0xF0`` el nibble alto).
    :ivar flag_bits: Bit de cada bandera de un campo ``FLAGS``.
    :ivar names: Nombre de cada valor conocido (se muestra como pista).
    :ivar variable: Campo final que absorbe el resto de los bytes: es el
        único que puede cambiar de tamaño al editarse.
    """

    key: str
    label: str
    kind: FieldKind
    offset: int
    size: int
    mode: FieldMode = FieldMode.EDITABLE
    mask: int | None = None
    flag_bits: dict[str, int] = field(default_factory=dict)
    names: dict[int, str] = field(default_factory=dict)
    variable: bool = False

    @property
    def bits(self) -> int:
        """Ancho en bits del valor."""
        return self.mask.bit_count() if self.mask else self.size * 8

    @property
    def shift(self) -> int:
        """Posición del bit menos significativo del valor dentro de ``size``."""
        return (self.mask & -self.mask).bit_length() - 1 if self.mask else 0

    def read(self, data: bytes) -> object:
        """Valor del campo tal como lo muestra el frontend."""
        chunk = data[self.offset : self.offset + self.size]
        match self.kind:
            case FieldKind.HEX:
                return format_value(self.kind, chunk)
            case FieldKind.IPV4:
                return ".".join(str(b) for b in chunk)
            case _:
                number = int.from_bytes(chunk, "big")
                if self.mask:
                    number = (number & self.mask) >> self.shift
                return format_value(self.kind, number, flag_bits=self.flag_bits)

    def read_int(self, data: bytes) -> int:
        """Valor numérico (para campos ``UINT`` y ``FLAGS``)."""
        number = int.from_bytes(data[self.offset : self.offset + self.size], "big")
        return (number & self.mask) >> self.shift if self.mask else number

    def hint(self, data: bytes) -> str | None:
        """Nombre del valor actual si es uno conocido."""
        if not self.names or self.kind is not FieldKind.UINT:
            return None
        return self.names.get(self.read_int(data))

    def write(self, data: bytearray, raw_value: object) -> None:
        """Escribe un valor del usuario en los bytes.

        :raises FieldValueError: Si no cabe o no tiene el formato.
        """
        value = parse_value(
            self.kind, raw_value, bits=self.bits, flag_bits=self.flag_bits
        )
        end = self.offset + self.size
        match self.kind:
            case FieldKind.HEX:
                if not self.variable and len(value) != self.size:
                    raise FieldValueError(
                        f"Debe tener exactamente {self.size} bytes "
                        f"({self.size * 2} dígitos hexadecimales)."
                    )
                data[self.offset : end if not self.variable else len(data)] = value
            case FieldKind.IPV4:
                data[self.offset : end] = bytes(int(p) for p in value.split("."))
            case _:
                current = int.from_bytes(data[self.offset : end], "big")
                if self.mask:
                    value = (current & ~self.mask) | (value << self.shift)
                data[self.offset : end] = value.to_bytes(self.size, "big")


@dataclass(frozen=True)
class Section:
    """Una parte del mensaje que se muestra como un encabezado propio."""

    key: str
    label: str
    offset: int
    length: int
    slots: tuple[Slot, ...]

    def slot(self, key: str) -> Slot | None:
        return next((s for s in self.slots if s.key == key), None)


MessageRule = Callable[[Packet, bytes, "list[Section]"], list[Issue]]


@dataclass(frozen=True)
class MessageSpec:
    """Un protocolo que se edita sobre bytes.

    :ivar locate: Devuelve la capa (``Raw``) de Scapy que lleva el mensaje,
        o ``None`` si el paquete no lo contiene.
    :ivar parse: Describe los bytes del mensaje como secciones; debe
        tolerar mensajes truncados o mal formados.
    :ivar checksum_section: Sección que contiene el campo ``chksum``
        automático, o ``None`` si el protocolo no lo tiene.
    :ivar checksum_span: Cuántos bytes iniciales cubre el checksum.
    """

    key: str
    label: str
    layer: LayerName
    locate: Callable[[Packet], Packet | None]
    parse: Callable[[bytes], list[Section]]
    rules: tuple[MessageRule, ...] = ()
    checksum_section: str | None = None
    checksum_span: Callable[[bytes], int] = len

    def recalculate(
        self, data: bytes, skip: frozenset[tuple[str, str]] = frozenset()
    ) -> bytes:
        """Devuelve el mensaje con el checksum recalculado.

        :param skip: Campos que el usuario fijó a mano y no se tocan.
        """
        if self.checksum_section is None:
            return data
        sections = self.parse(data)
        section = next((s for s in sections if s.key == self.checksum_section), None)
        slot = section.slot(CHECKSUM_KEY) if section else None
        if slot is None or (self.checksum_section, CHECKSUM_KEY) in skip:
            return data
        buffer = bytearray(data)
        buffer[slot.offset : slot.offset + 2] = b"\x00\x00"
        covered = bytes(buffer[: self.checksum_span(bytes(buffer))])
        buffer[slot.offset : slot.offset + 2] = internet_checksum(covered).to_bytes(
            2, "big"
        )
        return bytes(buffer)

    def is_consistent(self, data: bytes, slot_key: str) -> bool:
        """``True`` si el campo automático vale lo que se calcularía."""
        if slot_key != CHECKSUM_KEY or self.checksum_section is None:
            return True
        return self.recalculate(data) == data


# --- Utilidades para escribir parsers --------------------------------------

def uint(
    key: str, label: str, offset: int, size: int, **kwargs: object
) -> Slot:
    return Slot(key, label, FieldKind.UINT, offset, size, **kwargs)  # type: ignore[arg-type]


def ipv4(key: str, label: str, offset: int, **kwargs: object) -> Slot:
    return Slot(key, label, FieldKind.IPV4, offset, 4, **kwargs)  # type: ignore[arg-type]


def hexa(key: str, label: str, offset: int, size: int, **kwargs: object) -> Slot:
    return Slot(key, label, FieldKind.HEX, offset, size, **kwargs)  # type: ignore[arg-type]


def checksum(offset: int) -> Slot:
    return Slot(
        CHECKSUM_KEY, "Checksum", FieldKind.UINT, offset, 2, mode=FieldMode.AUTO
    )


def rest_section(key: str, label: str, data: bytes, offset: int) -> list[Section]:
    """Sección con los bytes que quedan sin interpretar (si los hay)."""
    if offset >= len(data):
        return []
    slot = hexa(
        "data", label, offset, len(data) - offset, variable=True
    )
    return [Section(key, label, offset, len(data) - offset, (slot,))]


def fits(data: bytes, offset: int, size: int) -> bool:
    """``True`` si ``size`` bytes desde ``offset`` están dentro del mensaje."""
    return offset + size <= len(data)
