"""Conversión y validación de los valores de los campos.

Cada tipo de campo (:class:`~.model.FieldKind`) sabe leer el valor que
manda el usuario y convertirlo al que usa Scapy, y mostrar el de Scapy en
un formato estable para el frontend.
"""

import re
from ipaddress import AddressValueError, IPv4Address
from typing import Any

from .model import FieldKind

_MAC_RE = re.compile(r"^[0-9a-fA-F]{2}([:-][0-9a-fA-F]{2}){5}$")
_HEX_SEPARATORS = re.compile(r"[\s:]")


class FieldValueError(ValueError):
    """El valor no se puede escribir en el campo (bloquea la edición)."""


def parse_value(
    kind: FieldKind,
    raw: Any,
    *,
    bits: int | None = None,
    flag_bits: dict[str, int] | None = None,
) -> Any:
    """Convierte el valor del usuario al que usa Scapy.

    :param kind: Tipo del campo.
    :param raw: Valor recibido del frontend.
    :param bits: Ancho en bits de un campo ``UINT``.
    :param flag_bits: Bit de cada bandera de un campo ``FLAGS``.
    :returns: Valor listo para asignarse al campo de Scapy.
    :raises FieldValueError: Si el valor no cabe o no tiene el formato.
    """
    match kind:
        case FieldKind.MAC:
            return _parse_mac(raw)
        case FieldKind.IPV4:
            return _parse_ipv4(raw)
        case FieldKind.UINT:
            return _parse_uint(raw, bits or 8)
        case FieldKind.FLAGS:
            return _parse_flags(raw, flag_bits or {})
        case FieldKind.HEX:
            return _parse_hex(raw)
    raise FieldValueError(f"Tipo de campo desconocido: {kind}")


def format_value(
    kind: FieldKind, value: Any, *, flag_bits: dict[str, int] | None = None
) -> Any:
    """Muestra un valor de Scapy en el formato que consume el frontend."""
    match kind:
        case FieldKind.MAC:
            return str(value).lower()
        case FieldKind.IPV4:
            return str(value)
        case FieldKind.UINT:
            return int(value)
        case FieldKind.FLAGS:
            bits = int(value)
            return [name for name, mask in (flag_bits or {}).items() if bits & mask]
        case FieldKind.HEX:
            return bytes(value).hex()
    raise FieldValueError(f"Tipo de campo desconocido: {kind}")


def _parse_mac(raw: Any) -> str:
    text = str(raw).strip()
    if not _MAC_RE.match(text):
        raise FieldValueError(
            "La MAC debe tener seis pares hexadecimales, p. ej. 00:11:22:aa:bb:cc."
        )
    return text.replace("-", ":").lower()


def _parse_ipv4(raw: Any) -> str:
    text = str(raw).strip()
    try:
        return str(IPv4Address(text))
    except AddressValueError as error:
        raise FieldValueError(
            "La dirección IPv4 debe tener cuatro números de 0 a 255, "
            "p. ej. 192.168.1.1."
        ) from error


def _parse_uint(raw: Any, bits: int) -> int:
    # `bool` es subclase de `int`; no se acepta como número.
    if isinstance(raw, bool):
        raise FieldValueError("Escribe un número entero.")
    try:
        number = int(str(raw).strip(), 0) if isinstance(raw, str) else int(raw)
    except (TypeError, ValueError) as error:
        raise FieldValueError("Escribe un número entero.") from error
    maximum = (1 << bits) - 1
    if not 0 <= number <= maximum:
        raise FieldValueError(f"El valor debe estar entre 0 y {maximum}.")
    return number


def _parse_flags(raw: Any, flag_bits: dict[str, int]) -> int:
    if not isinstance(raw, (list, tuple, set)):
        raise FieldValueError("Las banderas deben ser una lista de nombres.")
    unknown = [name for name in raw if name not in flag_bits]
    if unknown:
        raise FieldValueError(
            f"Bandera desconocida: {', '.join(map(str, unknown))}. "
            f"Opciones: {', '.join(flag_bits)}."
        )
    return sum(flag_bits[name] for name in set(raw))


def _parse_hex(raw: Any) -> bytes:
    text = _HEX_SEPARATORS.sub("", str(raw))
    if len(text) % 2:
        raise FieldValueError("El hexadecimal debe tener un número par de dígitos.")
    try:
        return bytes.fromhex(text)
    except ValueError as error:
        raise FieldValueError(
            "Solo se permiten dígitos hexadecimales (0-9, a-f)."
        ) from error
