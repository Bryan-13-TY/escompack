"""Opciones de IPv4 (RFC 791) y de TCP (RFC 9293), editadas sobre sus bytes.

Las dos listas de opciones tienen el mismo formato *TLV*:

- ``0`` (fin de la lista, EOL) y ``1`` (sin operación, NOP) miden un byte;
- las demás llevan un byte de tipo, un byte de longitud (que **incluye**
  el tipo y la propia longitud) y el valor.

Después de un EOL el resto de la zona de opciones es relleno en ceros, y
la zona completa mide un múltiplo de 4 bytes (lo que indican IHL o el
*data offset*, en palabras de 32 bits).

Como en los mensajes de :mod:`.messages`, cada opción es una
:class:`~.messages.Section` con sus campos ubicados por posición y editar
un campo es sobrescribir sus bits.

Las opciones también se pueden quitar, y agregar al final de la lista
desde un catálogo con valores por omisión (:attr:`OptionsSpec.addable`).
Al cambiar la estructura, el fin de lista y el relleno se rehacen: la
lista termina en un EOL seguido de ceros hasta un múltiplo de 4 bytes, o
sin EOL si ya mide un múltiplo de 4 (:meth:`OptionsSpec.rebuild`).
El motivo de no usar las opciones de Scapy es la fidelidad: al volver a
codificarlas Scapy normaliza lo que lee (no deja escribir una longitud
incoherente, cambia el relleno o descarta opciones que no reconoce), y
editar un campo alteraría bytes que el usuario no tocó.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from scapy.layers.inet import IP, TCP
from scapy.packet import NoPayload, Packet, Raw

from .messages import Section, fits, hexa, uint
from .model import Issue, LayerName, Severity

END_OF_LIST, NO_OPERATION = 0, 1
OPTION_HEADER = 2  # tipo y longitud
FIXED_HEADER = 20  # bytes de IPv4 y de TCP sin opciones
MAX_OPTIONS = 40  # IHL y data offset llegan a 15 palabras: 60 − 20 bytes

OptionRule = Callable[[Packet, bytes, list[Section]], list[Issue]]


@dataclass(frozen=True)
class OptionsSpec:
    """Lista de opciones de un encabezado de Scapy.

    :ivar header: Clave del encabezado dueño (``ipv4`` o ``tcp``); las
        secciones se llaman ``<header>_opt<n>``.
    :ivar words_attr: Campo de Scapy con el largo del encabezado en
        palabras de 32 bits (``ihl`` o ``dataofs``).
    :ivar names: Nombre de cada tipo de opción conocido.
    :ivar lengths: Longitudes válidas (con tipo y longitud) de las
        opciones de formato fijo.
    :ivar values: Campos del valor de una opción de tamaño correcto,
        o ``None`` para mostrarlo en hexadecimal.
    :ivar store: Escribe los bytes de las opciones en la capa antes de
        construir el paquete; recibe ``True`` si el usuario fijó a mano el
        largo del encabezado.
    :ivar rules: Reglas propias del protocolo, además de las comunes.
    :ivar addable: Opciones que se pueden agregar: tipo → bytes completos
        de la opción con sus valores por omisión.
    """

    header: str
    label: str
    layer: LayerName
    scapy_class: type[Packet]
    words_attr: str
    names: dict[int, str]
    lengths: dict[int, frozenset[int]]
    values: Callable[[int, int, int], list | None]
    store: Callable[[Packet, bytes, bool], None]
    rules: tuple[OptionRule, ...] = ()
    addable: dict[int, bytes] = field(default_factory=dict)

    @property
    def base(self) -> int:
        """Posición de la primera opción dentro del encabezado."""
        return FIXED_HEADER

    @property
    def prefix(self) -> str:
        return f"{self.header}_opt"

    @property
    def new_prefix(self) -> str:
        """Prefijo de las claves de las opciones agregadas (``tcp_new0``…)."""
        return f"{self.header}_new"

    @property
    def end_key(self) -> str:
        """Clave del fin de lista que se agrega al rehacer la lista."""
        return f"{self.prefix}_end"

    def items(self, data: bytes, sections: list[Section]) -> list[tuple[str, bytes]] | None:
        """Opciones de la lista como ``(clave, bytes)``, sin EOL ni relleno.

        :returns: ``None`` si la lista está mal formada (una longitud que
            no corresponde a lo que trae): moverla cambiaría cómo se lee.
        """
        result = []
        for section in sections:
            if section.key.endswith("_pad"):
                continue
            kind = data[section.offset]
            if kind == END_OF_LIST:
                continue
            if kind != NO_OPERATION:
                length = section.slot("length")
                if length is None or length.read_int(data) != section.length:
                    return None
            result.append(
                (section.key, data[section.offset : section.offset + section.length])
            )
        return result

    def kinds(self, data: bytes, sections: list[Section]) -> list[int]:
        """Tipo de cada opción de la lista, sin EOL ni relleno."""
        return [
            data[section.offset]
            for section in sections
            if not section.key.endswith("_pad") and data[section.offset] != END_OF_LIST
        ]

    def available(self, data: bytes, sections: list[Section]) -> list[int]:
        """Tipos del catálogo que se pueden agregar a esta lista.

        Cada opción va una sola vez por paquete (RFC 9293 §3.7.1, RFC 7323,
        RFC 2018 y RFC 2113). NOP es relleno y el protocolo permite
        repetirla, pero el catálogo también la ofrece solo si la lista no
        la trae, para que agregar desde la interfaz nunca duplique una
        opción (decisión del autor). Una lista con varias NOP sigue siendo
        válida: así vienen en las capturas.
        """
        present = set(self.kinds(data, sections))
        return [kind for kind in self.addable if kind not in present]

    @staticmethod
    def rebuild(options: list[bytes]) -> bytes:
        """Une las opciones y completa con EOL y ceros a un múltiplo de 4."""
        body = b"".join(options)
        return body + bytes(-len(body) % 4)

    def relabel(self, sections: list[Section], keys: list[str]) -> list[Section]:
        """Da a las secciones de una lista rehecha sus claves estables.

        :param keys: Clave de cada opción, en orden (sin EOL ni relleno).
        """
        result = []
        for index, section in enumerate(sections):
            if index < len(keys):
                result.append(replace(section, key=keys[index]))
            elif section.key.endswith("_pad"):
                result.append(section)
            else:
                result.append(replace(section, key=self.end_key))
        return result

    def region(self, layer: Packet) -> bytes:
        """Bytes de las opciones tal como llegaron.

        :param layer: Capa diseccionada (con sus bytes originales).
        :returns: Lo que hay entre el byte 20 y el final del encabezado
            según IHL o *data offset*; vacío si ese largo es menor que 20
            (encabezado mal formado) o no hay bytes originales.
        """
        original = getattr(layer, "original", None)
        if not original:
            return b""
        end = int(getattr(layer, self.words_attr) or 0) * 4
        return bytes(original[FIXED_HEADER : min(end, len(original))])

    def parse(self, data: bytes) -> list[Section]:
        """Describe la zona de opciones como una sección por opción.

        Tolera opciones mal formadas: una longitud menor que 2 o que se
        sale de la zona deja el resto como el valor de esa opción.
        """
        sections: list[Section] = []
        offset = index = 0
        while offset < len(data):
            kind = data[offset]
            label = f"Opción {index + 1}: {self.names.get(kind, f'tipo {kind}')}"
            key = f"{self.prefix}{index}"
            kind_slot = uint("kind", "Tipo", offset, 1, names=self.names)
            if kind == END_OF_LIST:
                sections.append(Section(key, label, offset, 1, (kind_slot,)))
                offset += 1
                if offset < len(data):
                    sections.append(self._padding(data, offset))
                return sections
            if kind == NO_OPERATION or not fits(data, offset, OPTION_HEADER):
                sections.append(Section(key, label, offset, 1, (kind_slot,)))
                offset, index = offset + 1, index + 1
                continue
            length = data[offset + 1]
            value_at = offset + OPTION_HEADER
            # longitud < 2: no se sabe dónde termina; se toma el resto
            end = len(data) if length < OPTION_HEADER else min(offset + length, len(data))
            slots = [
                kind_slot,
                uint("length", "Longitud (con tipo y longitud)", offset + 1, 1),
                *self._value(kind, length, value_at, end - value_at),
            ]
            sections.append(Section(key, label, offset, end - offset, tuple(slots)))
            offset, index = end, index + 1
        return sections

    def _value(self, kind: int, length: int, at: int, size: int) -> list:
        """Campos del valor; hexadecimal si el tamaño no es el de su formato."""
        expected = self.lengths.get(kind)
        if expected is not None and length in expected and size == length - OPTION_HEADER:
            slots = self.values(kind, at, size)
            if slots is not None:
                return slots
        return [hexa("value", "Valor (hex)", at, size)] if size else []

    def _padding(self, data: bytes, offset: int) -> Section:
        size = len(data) - offset
        return Section(
            f"{self.prefix}_pad", "Relleno después del fin de lista", offset, size,
            (hexa("value", "Relleno (hex)", offset, size),),
        )

    def check(self, packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
        """Reglas comunes a las dos listas más las del protocolo."""
        issues: list[Issue] = []
        for section in sections:
            if section.key == f"{self.prefix}_pad":
                if any(data[section.offset : section.offset + section.length]):
                    issues.append(_warn(
                        f"{self.header}_option_padding",
                        "Después del fin de lista el relleno debe ir en ceros.",
                        section.key, "value"))
                continue
            kind = data[section.offset]
            if kind not in self.names:
                issues.append(_warn(
                    f"{self.header}_unknown_option",
                    f"La opción {kind} de {self.label} no está asignada.",
                    section.key, "kind"))
            if kind in (END_OF_LIST, NO_OPERATION):
                continue
            length_slot = section.slot("length")
            if length_slot is None:
                issues.append(_warn(
                    f"{self.header}_option_truncated",
                    "La opción no trae su byte de longitud.", section.key, "kind"))
                continue
            declared = length_slot.read_int(data)
            if declared < OPTION_HEADER or declared != section.length:
                issues.append(_warn(
                    f"{self.header}_option_truncated",
                    f"La opción declara {declared} bytes pero la lista trae "
                    f"{section.length}.", section.key, "length"))
            elif kind in self.lengths and declared not in self.lengths[kind]:
                valid = " o ".join(str(n) for n in sorted(self.lengths[kind]))
                issues.append(_warn(
                    f"{self.header}_option_length",
                    f"La opción {self.names[kind]} mide {valid} bytes, no {declared}.",
                    section.key, "length"))
        seen: set[int] = set()
        for section in sections:
            if section.key.endswith("_pad"):
                continue
            kind = data[section.offset]
            if kind in (END_OF_LIST, NO_OPERATION):
                continue
            if kind in seen:
                issues.append(_warn(
                    f"{self.header}_option_repeated",
                    f"La opción {self.names.get(kind, kind)} ya está en la lista; "
                    "cada opción va una sola vez.", section.key, "kind"))
            seen.add(kind)
        for rule in self.rules:
            issues.extend(rule(packet, data, sections))
        return issues


def _warn(code: str, message: str, header: str, field_key: str | None = None) -> Issue:
    return Issue(severity=Severity.WARNING, code=code, message=message,
                 header=header, field=field_key)


# --- IPv4 ------------------------------------------------------------------

IPV4_ROUTER_ALERT = 148

# Tipos de la IANA en uso: el byte de tipo junta el bit «copiar en los
# fragmentos», la clase (2 bits) y el número (5 bits).
IPV4_NAMES = {
    0: "Fin de la lista (EOL)", 1: "Sin operación (NOP)", 7: "Record Route",
    68: "Timestamp", 130: "Security", 131: "Loose Source Route",
    136: "Stream ID", 137: "Strict Source Route",
    IPV4_ROUTER_ALERT: "Router Alert",
}
IPV4_LENGTHS = {IPV4_ROUTER_ALERT: frozenset({4}), 136: frozenset({4})}


def _ipv4_values(kind: int, at: int, size: int) -> list | None:
    if kind == IPV4_ROUTER_ALERT:
        return [uint("alert", "Valor (0 = examinar el paquete)", at, 2,
                     names={0: "Examinar el paquete"})]
    return None


def _ipv4_rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    issues = []
    for section in sections:
        alert = section.slot("alert")
        if alert is not None and alert.read_int(data) != 0:
            issues.append(_warn(
                "ip_router_alert_value",
                "En Router Alert solo el valor 0 («examinar el paquete») está "
                "definido (RFC 2113).", section.key, "alert"))
    return issues


def _store_ipv4(layer: Packet, data: bytes, _keep_length: bool) -> None:
    """Pone las opciones como bytes; Scapy calcula IHL y el checksum con ellas."""
    layer.options = [Raw(data)] if data else []


# Valores por omisión de las opciones que se pueden agregar.
IPV4_ADDABLE = {
    NO_OPERATION: b"\x01",
    IPV4_ROUTER_ALERT: b"\x94\x04\x00\x00",  # examinar el paquete
}

IPV4_OPTIONS = OptionsSpec(
    header="ipv4",
    label="IPv4",
    layer=LayerName.INTERNET,
    scapy_class=IP,
    words_attr="ihl",
    names=IPV4_NAMES,
    lengths=IPV4_LENGTHS,
    values=_ipv4_values,
    rules=(_ipv4_rules,),
    store=_store_ipv4,
    addable=IPV4_ADDABLE,
)


# --- TCP -------------------------------------------------------------------

TCP_MSS, TCP_WSCALE, TCP_SACK_OK, TCP_SACK, TCP_TIMESTAMP = 2, 3, 4, 5, 8
TCP_SYN = 0x02
MAX_WINDOW_SHIFT = 14  # RFC 7323, §2.3

TCP_NAMES = {
    0: "Fin de la lista (EOL)", 1: "Sin operación (NOP)",
    TCP_MSS: "Tamaño máximo de segmento (MSS)",
    TCP_WSCALE: "Escala de ventana", TCP_SACK_OK: "SACK permitido",
    TCP_SACK: "SACK", TCP_TIMESTAMP: "Marcas de tiempo",
    28: "User Timeout", 29: "TCP-AO", 30: "Multipath TCP", 34: "Fast Open",
}
TCP_LENGTHS = {
    TCP_MSS: frozenset({4}), TCP_WSCALE: frozenset({3}),
    TCP_SACK_OK: frozenset({2}), TCP_TIMESTAMP: frozenset({10}),
    TCP_SACK: frozenset({10, 18, 26, 34}),  # de 1 a 4 bloques de 8 bytes
    28: frozenset({4}),
}
# Opciones que solo tienen sentido en un SYN (RFC 9293 §3.7.1, RFC 7323
# §2.2 y RFC 2018 §2).
TCP_SYN_ONLY = (TCP_MSS, TCP_WSCALE, TCP_SACK_OK)


def _tcp_values(kind: int, at: int, size: int) -> list | None:
    match kind:
        case 2:
            return [uint("mss", "MSS (bytes)", at, 2)]
        case 3:
            return [uint("shift", "Desplazamiento (ventana × 2^n)", at, 1)]
        case 4:
            return []
        case 5:
            slots = []
            for block in range(size // 8):
                base = at + block * 8
                slots += [
                    uint(f"left{block}", f"Bloque {block + 1}: borde izquierdo", base, 4),
                    uint(f"right{block}", f"Bloque {block + 1}: borde derecho", base + 4, 4),
                ]
            return slots
        case 8:
            return [
                uint("tsval", "Marca de tiempo propia (TSval)", at, 4),
                uint("tsecr", "Marca de tiempo de eco (TSecr)", at + 4, 4),
            ]
    return None


def _tcp_rules(packet: Packet, data: bytes, sections: list[Section]) -> list[Issue]:
    issues = []
    is_syn = bool(int(packet[TCP].flags) & TCP_SYN)
    for section in sections:
        if section.key.endswith("_pad"):
            continue
        kind = data[section.offset]
        if kind in TCP_SYN_ONLY and not is_syn:
            issues.append(_warn(
                "tcp_option_needs_syn",
                f"La opción {TCP_NAMES[kind]} solo se envía en un segmento SYN; "
                "en los demás el receptor la ignora.", section.key, "kind"))
        shift = section.slot("shift")
        if shift is not None and shift.read_int(data) > MAX_WINDOW_SHIFT:
            issues.append(_warn(
                "tcp_wscale_too_big",
                f"El desplazamiento máximo de la escala de ventana es "
                f"{MAX_WINDOW_SHIFT}; un valor mayor se toma como {MAX_WINDOW_SHIFT} "
                "(RFC 7323).", section.key, "shift"))
    return issues


def _store_tcp(layer: Packet, data: bytes, keep_length: bool) -> None:
    """Escribe las opciones de TCP sin pasar por el codificador de Scapy.

    Scapy solo acepta las opciones como una lista que vuelve a codificar
    (y normaliza). Por eso se vacía esa lista y los bytes se ponen al
    inicio de la carga: el segmento queda idéntico y Scapy calcula el
    checksum sobre él. El *data offset* deja de poder calcularse solo, así
    que se escribe aquí salvo que el usuario lo haya fijado a mano.

    :param keep_length: ``True`` si el usuario fijó el *data offset*.
    """
    layer.options = []
    if not keep_length:
        layer.dataofs = (FIXED_HEADER + len(data) + 3) // 4
    if not data:
        return
    upper = layer.payload
    body = b"" if isinstance(upper, NoPayload) else bytes(upper)
    layer.remove_payload()
    layer.add_payload(Raw(data + body))


TCP_ADDABLE = {
    NO_OPERATION: b"\x01",
    TCP_MSS: b"\x02\x04\x05\xb4",  # 1460 = 1500 − 20 (IP) − 20 (TCP)
    TCP_WSCALE: b"\x03\x03\x07",  # ventana × 128
    TCP_SACK_OK: b"\x04\x02",
    TCP_SACK: b"\x05\x0a" + bytes(8),  # un bloque
    TCP_TIMESTAMP: b"\x08\x0a" + bytes(8),
}

TCP_OPTIONS = OptionsSpec(
    header="tcp",
    label="TCP",
    layer=LayerName.TRANSPORT,
    scapy_class=TCP,
    words_attr="dataofs",
    names=TCP_NAMES,
    lengths=TCP_LENGTHS,
    values=_tcp_values,
    rules=(_tcp_rules,),
    store=_store_tcp,
    addable=TCP_ADDABLE,
)
