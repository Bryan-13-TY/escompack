"""Modelos de datos del motor de edición de paquetes.

Definen cómo se representa un paquete ante el frontend (capas,
encabezados y campos), cómo se piden los cambios y cómo se informan los
problemas encontrados al validarlos.
"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class LayerName(StrEnum):
    """Capas del modelo TCP/IP, en el orden en que se muestran."""

    LINK = "link"
    INTERNET = "internet"
    TRANSPORT = "transport"
    APPLICATION = "application"


class FieldKind(StrEnum):
    """Tipo de valor de un campo; decide cómo se escribe y se valida."""

    MAC = "mac"
    IPV4 = "ipv4"
    UINT = "uint"
    FLAGS = "flags"
    HEX = "hex"


class FieldMode(StrEnum):
    """Qué puede hacer el usuario con un campo."""

    EDITABLE = "editable"
    AUTO = "auto"
    READONLY = "readonly"


class Severity(StrEnum):
    """Gravedad de un problema; solo `ERROR` impide aplicar los cambios."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ChangeAction(StrEnum):
    """Qué hace un cambio: escribir un campo, o agregar o quitar una opción."""

    SET = "set"
    ADD = "add"
    REMOVE = "remove"


class Issue(BaseModel):
    """Problema encontrado al validar un paquete."""

    severity: Severity
    code: str
    message: str
    header: str | None = None
    field: str | None = None


class FieldView(BaseModel):
    """Un campo de un encabezado tal como lo ve el usuario.

    :ivar consistent: Solo en campos automáticos. ``False`` si el valor
        del paquete no es el que se calcularía (p. ej. checksum forzado).
    :ivar choices: Opciones válidas de un campo de banderas.
    :ivar hint: Nombre del valor actual cuando es uno conocido
        (p. ej. «Hello» para el tipo 0 de PIM).
    :ivar bits: Solo en campos ``uint``: ancho en bits, para que el
        frontend sepa el máximo (``2**bits - 1``) antes de mandar el valor.
    """

    key: str
    label: str
    kind: FieldKind
    mode: FieldMode
    value: Any
    consistent: bool = True
    choices: list[str] = Field(default_factory=list)
    hint: str | None = None
    bits: int | None = None


class OptionChoice(BaseModel):
    """Una opción que se puede agregar a un encabezado (IPv4 o TCP)."""

    kind: int
    label: str


class HeaderView(BaseModel):
    """Un encabezado (Ethernet, IPv4, ICMP…) con sus campos.

    :ivar addable: Solo en IPv4 y TCP: las opciones que se le pueden
        agregar (al final de su lista); una lista vacía si ya no queda
        ninguna. ``None`` en los encabezados sin lista de opciones.
    :ivar removable: Solo en una opción de IPv4 o TCP: se puede quitar.
    """

    key: str
    label: str
    offset: int
    length: int
    fields: list[FieldView]
    addable: list[OptionChoice] | None = None
    removable: bool = False


class LayerView(BaseModel):
    """Una capa TCP/IP con los encabezados que contiene (puede estar vacía)."""

    name: LayerName
    headers: list[HeaderView]


class PacketView(BaseModel):
    """Paquete completo: sus cuatro capas y sus bytes en hexadecimal."""

    layers: list[LayerView]
    hex: str


class FieldChange(BaseModel):
    """Cambio pedido por el usuario sobre un campo o una lista de opciones.

    Con ``action`` ``set`` (por omisión) escribe ``value`` en el campo
    ``field`` del encabezado ``header``. Con ``add`` agrega al final de la
    lista de opciones de IPv4 o TCP la opción de tipo ``value``: ``header``
    es la clave nueva que la identifica (``ipv4_new<n>`` o ``tcp_new<n>``)
    y ``field`` no se usa. Con ``remove`` quita la opción ``header``.

    :ivar manual: Obligatorio para editar un campo automático: indica que
        el usuario quiere fijar ese valor, aunque sea incoherente.
    """

    header: str
    field: str = ""
    value: Any = None
    manual: bool = False
    action: ChangeAction = ChangeAction.SET


class PreviewResult(BaseModel):
    """Resultado de aplicar cambios a un paquete.

    :ivar valid: ``False`` si hubo errores; en ese caso ``packet`` es
        ``None`` y no se construyó ningún paquete.
    """

    valid: bool
    issues: list[Issue]
    packet: PacketView | None = None
