"""Motor de edición de paquetes por capas TCP/IP.

Flujo de :meth:`PacketEditor.apply`:

1. **Disección**: los bytes se interpretan con Scapy.
2. **Cambios**: cada :class:`~.model.FieldChange` se valida y se escribe.
   Un valor que no cabe en el campo es un *error* y cancela todo.
3. **Recálculo**: los campos automáticos (longitudes, checksums…) que el
   usuario no fijó a mano se borran para que Scapy los calcule al
   construir el paquete. Las opciones de IPv4 y TCP se escriben con sus
   bytes (editados o no), sin que Scapy las vuelva a codificar.
4. **Validación**: sobre el paquete resultante se aplican las reglas de
   cada encabezado y se detectan los campos automáticos que no
   corresponden al valor calculado. Solo producen *advertencias*: el
   usuario puede enviar paquetes incoherentes a propósito.

El motor no guarda nada; es una función de ``bytes`` y cambios a
``bytes`` y avisos, lo que lo hace fácil de probar.
"""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field

from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.l2 import Ether
from scapy.packet import NoPayload, Packet, Padding, Raw

from .headers import HEADERS, HEADERS_BY_KEY, MESSAGES, FieldSpec, HeaderSpec
from .messages import MessageSpec, Section
from .options import MAX_OPTIONS, NO_OPERATION, OptionsSpec
from .model import (
    ChangeAction,
    FieldChange,
    FieldKind,
    FieldMode,
    FieldView,
    HeaderView,
    Issue,
    LayerName,
    LayerView,
    OptionChoice,
    PacketView,
    PreviewResult,
    Severity,
)
from .values import FieldValueError, format_value, parse_value


@dataclass(frozen=True)
class EditOutcome:
    """Resultado de :meth:`PacketEditor.apply`.

    :ivar result: Lo que se muestra al usuario.
    :ivar data: Bytes del paquete resultante, o ``None`` si hubo errores.
    """

    result: PreviewResult
    data: bytes | None


def _layers(packet: Packet) -> Iterator[Packet]:
    """Recorre las capas de Scapy de afuera hacia adentro."""
    layer = packet
    while not isinstance(layer, NoPayload):
        yield layer
        layer = layer.payload


# Protocolos IP que el motor interpreta por sus bytes. Según qué módulos
# haya cargado Scapy, podría disecar la carga con su propia capa (IGMP) y
# reconstruirla alterada; por eso se deja siempre como ``Raw``.
_RAW_IP_PROTOCOLS = frozenset({2, 103})


def _dissect(raw: bytes) -> Packet:
    """Interpreta una trama Ethernet dejando como ``Raw`` las cargas ajenas.

    :param raw: Trama completa, con su relleno si lo tiene.
    :returns: Los paquetes de Scapy encadenados, en los que la carga de
        IGMP, DVMRP y PIM (que el motor edita por bytes) y la de TCP y UDP
        nunca es una capa de Scapy: así no se reconstruye con cambios.
    """
    packet = Ether(raw)
    ip = packet.getlayer(IP)
    if ip is not None and ip.proto in _RAW_IP_PROTOCOLS:
        _make_payload_raw(ip)
        if ip.ihl == 5 and ip.options:
            # Scapy 2.8 agrega una opción Router Alert al diseccionar IGMP
            # aunque la cabecera no la traiga; así no se altera al rearmarlo.
            ip.options = []
    for transport in (TCP, UDP):
        layer = packet.getlayer(transport)
        if layer is not None:
            _make_payload_raw(layer)
    return packet


def _make_payload_raw(layer: Packet) -> None:
    """Sustituye la carga de ``layer`` por ``Raw`` con los bytes recibidos."""
    upper = layer.payload
    if isinstance(upper, (Raw, NoPayload, Padding)):
        return
    body = bytes(upper.original)  # los bytes recibidos, sin reconstruir
    padding = next((l for l in _layers(upper) if type(l) is Padding), None)
    layer.remove_payload()
    layer.add_payload(Raw(body))
    if padding is not None:
        layer.payload.add_payload(Padding(bytes(padding.load)))


def _find(packet: Packet, spec: HeaderSpec) -> Packet | None:
    """Primera capa de la clase exacta del encabezado.

    Se compara el tipo exacto (no ``isinstance``) para no confundir, por
    ejemplo, ``IPerror`` o ``Padding`` con ``IP`` o ``Raw``.
    """
    return next(
        (layer for layer in _layers(packet) if type(layer) is spec.scapy_class),
        None,
    )


def _located(packet: Packet) -> list[tuple[MessageSpec, Packet]]:
    """Mensajes editados sobre bytes que contiene el paquete, con su ``Raw``."""
    found = []
    for spec in MESSAGES:
        layer = spec.locate(packet)
        if layer is not None:
            found.append((spec, layer))
    return found


@dataclass
class _MessageEdit:
    """Mensaje en edición: sus bytes, su estructura y lo que se tocó."""

    spec: MessageSpec
    layer: Packet
    data: bytearray
    sections: list[Section]
    manual: set[tuple[str, str]] = field(default_factory=set)
    touched: bool = False


@dataclass
class _OptionsEdit:
    """Lista de opciones (IPv4 o TCP) en edición, con sus bytes originales."""

    spec: OptionsSpec
    layer: Packet
    data: bytearray
    sections: list[Section]
    manual: set[tuple[str, str]] = field(default_factory=set)
    touched: bool = False
    removed: list[str] = field(default_factory=list)
    added: list[tuple[str, int]] = field(default_factory=list)

    def restructure(self) -> Issue | None:
        """Quita y agrega las opciones pedidas y rehace la lista.

        Las opciones que quedan conservan su clave (``tcp_opt3`` sigue
        siendo la misma opción aunque se quite ``tcp_opt1``) y las nuevas
        usan la suya (``tcp_new0``), para que los cambios de campo que
        vienen después las encuentren.

        :returns: Un error si la lista está mal formada o ya no cabe.
        """
        spec = self.spec
        items = spec.items(bytes(self.data), self.sections)
        if items is None:
            return Issue(
                severity=Severity.ERROR, code="options_malformed",
                message=f"La lista de opciones de {spec.label} está mal formada: "
                        "corrige sus longitudes antes de agregar o quitar opciones.",
                header=spec.header,
            )
        kept = [(key, data) for key, data in items if key not in self.removed]
        present = {data[0] for _key, data in kept}
        for key, kind in self.added:
            if kind != NO_OPERATION and kind in present:
                return Issue(
                    severity=Severity.ERROR, code="option_repeated",
                    message=f"La opción {spec.names[kind]} ya está en la lista de "
                            f"{spec.label}; cada opción va una sola vez.",
                    header=key,
                )
            present.add(kind)
        kept += [(key, spec.addable[kind]) for key, kind in self.added]
        rebuilt = spec.rebuild([data for _key, data in kept])
        if len(rebuilt) > MAX_OPTIONS:
            return Issue(
                severity=Severity.ERROR, code="options_too_long",
                message=f"Las opciones de {spec.label} ocuparían {len(rebuilt)} bytes; "
                        f"el máximo es {MAX_OPTIONS}.",
                header=spec.header,
            )
        self.data = bytearray(rebuilt)
        self.sections = spec.relabel(spec.parse(rebuilt), [key for key, _data in kept])
        self.touched = True
        return None

    def renames(self) -> dict[str, str]:
        """Clave posicional de cada sección rehecha → su clave estable."""
        if not self.touched:
            return {}
        positional = self.spec.parse(bytes(self.data))
        return {
            old.key: new.key
            for old, new in zip(positional, self.sections)
            if old.key != new.key
        }

    def store(self, manual: set[tuple[int, str]]) -> None:
        """Escribe las opciones en la capa antes de construir el paquete."""
        keep_length = (id(self.layer), self.spec.words_attr) in manual
        self.spec.store(self.layer, bytes(self.data), keep_length)


def _option_edits(packet: Packet) -> list[_OptionsEdit]:
    """Listas de opciones del paquete, leídas de los bytes recibidos.

    Se leen antes de tocar el paquete: dependen del IHL o del *data
    offset* original, que el recálculo borra.
    """
    edits = []
    for spec, layer in _present_headers(packet):
        if spec.options is not None and layer is not None:
            data = spec.options.region(layer)
            edits.append(
                _OptionsEdit(spec.options, layer, bytearray(data), spec.options.parse(data))
            )
    return edits


def _present_headers(packet: Packet) -> list[tuple[HeaderSpec, Packet | None]]:
    """Encabezados del catálogo presentes en el paquete, en orden de capa.

    La carga (``payload``) se ofrece aunque esté vacía cuando hay un
    lugar claro donde agregarla: al final de una trama IP o de un eco ICMP.
    """
    found: list[tuple[HeaderSpec, Packet | None]] = []
    claimed = {id(layer) for _spec, layer in _located(packet)}
    for spec in HEADERS:
        layer = _find(packet, spec)
        if layer is not None and id(layer) in claimed:
            continue  # la carga la interpreta un protocolo (IGMP, MSDP…)
        if layer is None and spec.key == "payload" and _accepts_payload(packet):
            found.append((spec, None))
        elif layer is not None:
            found.append((spec, layer))
    return found


def _accepts_payload(packet: Packet) -> bool:
    last = [layer for layer in _layers(packet) if type(layer) is not Padding][-1]
    if isinstance(last, ICMP):
        return last.type in (0, 8)
    return isinstance(last, (IP, TCP, UDP))


def _effective_mode(field_spec: FieldSpec, root: Packet) -> FieldMode:
    """Modo real del campo: un automático que Scapy no sabe calcular es editable."""
    if (
        field_spec.mode is FieldMode.AUTO
        and field_spec.recalculable is not None
        and not field_spec.recalculable(root)
    ):
        return FieldMode.EDITABLE
    return field_spec.mode


def _strip_padding(packet: Packet) -> bytes:
    """Quita el relleno de la trama y devuelve sus bytes.

    El relleno (p. ej. hasta 60 bytes en Ethernet) no forma parte de IP;
    si se dejara, Scapy lo sumaría a la longitud total al recalcularla.
    """
    padding = next((l for l in _layers(packet) if type(l) is Padding), None)
    if padding is None:
        return b""
    data = bytes(padding.load)
    padding.underlayer.remove_payload()
    return data


def _drop_caches(packet: Packet) -> None:
    """Obliga a Scapy a reconstruir todas las capas al serializar."""
    for layer in _layers(packet):
        layer.raw_packet_cache = None


def _auto_fields(
    root: Packet,
) -> Iterator[tuple[HeaderSpec, Packet, FieldSpec]]:
    for spec, layer in _present_headers(root):
        if layer is None:
            continue
        for field_spec in spec.fields:
            if field_spec.when is not None and not field_spec.when(root):
                continue
            if _effective_mode(field_spec, root) is FieldMode.AUTO:
                yield spec, layer, field_spec


class PacketEditor:
    """Representa, edita y valida un paquete Ethernet por capas TCP/IP."""

    def dissect(self, raw: bytes) -> PacketView:
        """Representa los bytes de un paquete por capas.

        :param raw: Trama Ethernet completa.
        :returns: Las cuatro capas con sus encabezados y campos.
        """
        return self._view(raw)

    def validate(self, raw: bytes) -> list[Issue]:
        """Advertencias de un paquete sin modificarlo."""
        return self._warnings(raw)

    def apply(self, raw: bytes, changes: Sequence[FieldChange]) -> EditOutcome:
        """Aplica cambios a un paquete y valida el resultado.

        :param raw: Trama Ethernet original.
        :param changes: Cambios pedidos, en orden.
        :returns: La vista del paquete resultante y sus bytes; si algún
            cambio es inválido, solo los errores y ``data=None``.
        """
        if not changes:
            return self._outcome(raw, raw, [])

        packet = _dissect(raw)
        padding = _strip_padding(packet)
        unpadded_length = len(raw) - len(padding)
        manual: set[tuple[int, str]] = set()
        messages = [
            _MessageEdit(spec, layer, bytearray(layer.load), spec.parse(bytes(layer.load)))
            for spec, layer in _located(packet)
        ]
        options = _option_edits(packet)
        # primero la estructura (agregar y quitar opciones), luego los campos
        errors = _restructure(options, changes)

        for change in changes:
            if change.action is not ChangeAction.SET:
                continue
            error = self._apply_change(packet, change, manual, messages, options)
            if error is not None:
                errors.append(error)
        if errors:
            return EditOutcome(PreviewResult(valid=False, issues=errors), None)

        for edit in messages:
            if edit.touched:
                data = edit.spec.recalculate(bytes(edit.data), frozenset(edit.manual))
                edit.layer.load = data

        for spec, layer in _present_headers(packet):
            if layer is not None and spec.normalize is not None:
                spec.normalize(layer)
        for _spec, layer, field_spec in _auto_fields(packet):
            if (id(layer), field_spec.attr) not in manual:
                layer.delfieldval(field_spec.attr)
        for edit in options:
            edit.store(manual)
        _drop_caches(packet)

        try:
            data = bytes(packet)
        except Exception:  # noqa: BLE001 - Scapy no documenta sus errores
            return EditOutcome(
                PreviewResult(valid=False, issues=[Issue(
                    severity=Severity.ERROR,
                    code="build_failed",
                    message="No se pudo construir el paquete con esos valores.",
                )]),
                None,
            )
        # El relleno solo se conserva si el contenido no cambió de tamaño.
        if len(data) == unpadded_length:
            data += padding
        renames = {old: new for edit in options for old, new in edit.renames().items()}
        return self._outcome(raw, data, self._recalculated(raw, data, changes), renames)

    # --- Cambios ------------------------------------------------------

    def _apply_change(
        self,
        packet: Packet,
        change: FieldChange,
        manual: set[tuple[int, str]],
        messages: list[_MessageEdit],
        options: list[_OptionsEdit],
    ) -> Issue | None:
        """Escribe un cambio en el paquete; devuelve un error si no procede."""
        spec = HEADERS_BY_KEY.get(change.header)
        if spec is None:
            return self._apply_section_change([*options, *messages], change)
        field_spec = next((f for f in spec.fields if f.key == change.field), None)
        if field_spec is None:
            return _error("unknown_field",
                          f"El encabezado {spec.label} no tiene el campo «{change.field}».",
                          change)

        layer = _find(packet, spec)
        if layer is not None and any(m.layer is layer for m in messages):
            return _error(
                "payload_is_message",
                "Estos datos son un mensaje de protocolo: edita sus campos.",
                change,
            )
        if layer is None and not (spec.key == "payload" and _accepts_payload(packet)):
            return _error("header_missing",
                          f"El paquete no tiene encabezado {spec.label}.", change)
        if field_spec.when is not None and not field_spec.when(packet):
            return _error("field_unavailable",
                          f"El campo {field_spec.label} no aplica con los valores actuales.",
                          change)

        mode = _effective_mode(field_spec, packet)
        if mode is FieldMode.READONLY:
            return _error("readonly", f"El campo {field_spec.label} no se puede editar.",
                          change)
        if mode is FieldMode.AUTO and not change.manual:
            return _error(
                "auto_requires_manual",
                f"{field_spec.label} se calcula solo. Activa el modo manual "
                "para fijar un valor.",
                change,
            )

        try:
            value = parse_value(
                field_spec.kind,
                change.value,
                bits=field_spec.bits,
                flag_bits=field_spec.flag_bits,
            )
        except FieldValueError as error:
            return _error("invalid_value", str(error), change)

        if layer is None:  # carga nueva al final del paquete
            last = [l for l in _layers(packet) if type(l) is not Padding][-1]
            layer = Raw()
            last.add_payload(layer)
        setattr(layer, field_spec.attr, value)
        if mode is FieldMode.AUTO:
            manual.add((id(layer), field_spec.attr))
        return None

    @staticmethod
    def _apply_section_change(
        edits: list[_OptionsEdit | _MessageEdit], change: FieldChange
    ) -> Issue | None:
        """Escribe un cambio sobre bytes: una opción de IPv4 o TCP, o un
        mensaje (IGMP, DVMRP, PIM, MSDP)."""
        for edit in edits:
            section = next((s for s in edit.sections if s.key == change.header), None)
            if section is not None:
                break
        else:
            prefixes = [f"{m.key}_" for m in MESSAGES] + [
                prefix
                for spec in HEADERS if spec.options is not None
                for prefix in (spec.options.prefix, spec.options.new_prefix)
            ]
            known = any(change.header == m.key for m in MESSAGES) or any(
                change.header.startswith(prefix) for prefix in prefixes
            )
            if known:
                return _error(
                    "header_missing",
                    f"El paquete no tiene la sección «{change.header}».",
                    change,
                )
            return _error("unknown_header",
                          f"El encabezado «{change.header}» no existe.", change)

        slot = section.slot(change.field)
        if slot is None:
            return _error("unknown_field",
                          f"{section.label} no tiene el campo «{change.field}».",
                          change)
        if slot.mode is FieldMode.READONLY:
            return _error("readonly", f"El campo {slot.label} no se puede editar.",
                          change)
        if slot.mode is FieldMode.AUTO and not change.manual:
            return _error(
                "auto_requires_manual",
                f"{slot.label} se calcula solo. Activa el modo manual "
                "para fijar un valor.",
                change,
            )
        try:
            slot.write(edit.data, change.value)
        except FieldValueError as error:
            return _error("invalid_value", str(error), change)
        edit.touched = True
        if slot.mode is FieldMode.AUTO:
            edit.manual.add((section.key, slot.key))
        return None

    # --- Resultado ----------------------------------------------------

    def _outcome(
        self,
        original: bytes,
        data: bytes,
        extra: list[Issue],
        renames: dict[str, str] | None = None,
    ) -> EditOutcome:
        """Vista y problemas del paquete resultante.

        :param renames: Claves posicionales de las opciones → sus claves
            estables, si se agregaron o quitaron opciones.
        """
        issues = self._warnings(data) + extra
        view = self._view(data)
        if renames:
            for layer in view.layers:
                for header in layer.headers:
                    header.key = renames.get(header.key, header.key)
            for issue in issues:
                if issue.header is not None:
                    issue.header = renames.get(issue.header, issue.header)
        result = PreviewResult(valid=True, issues=issues, packet=view)
        return EditOutcome(result, data)

    def _warnings(self, data: bytes) -> list[Issue]:
        """Reglas de cada encabezado y campos automáticos incoherentes."""
        packet = _dissect(data)
        issues: list[Issue] = []
        for spec, layer in _present_headers(packet):
            if layer is None:
                continue
            for rule in spec.rules:
                issues.extend(rule(packet))
        for edit in _option_edits(packet):
            issues.extend(edit.spec.check(packet, bytes(edit.data), edit.sections))
        for message, layer in _located(packet):
            payload = bytes(layer.load)
            sections = message.parse(payload)
            for rule in message.rules:
                issues.extend(rule(packet, payload, sections))
            for section in sections:
                for slot in section.slots:
                    if slot.mode is FieldMode.AUTO and not message.is_consistent(
                        payload, slot.key
                    ):
                        issues.append(_inconsistent(section.label, slot.label,
                                                    section.key, slot.key))
        for spec, layer, field_spec in _auto_fields(packet):
            if not self._is_consistent(data, spec, field_spec):
                issues.append(
                    Issue(
                        severity=Severity.WARNING,
                        code="auto_inconsistent",
                        message=(
                            f"{field_spec.label} de {spec.label} no es el "
                            "valor que se calcularía; el paquete es incoherente."
                        ),
                        header=spec.key,
                        field=field_spec.key,
                    )
                )
        return issues

    def _recalculated(
        self, original: bytes, data: bytes, changes: Sequence[FieldChange]
    ) -> list[Issue]:
        """Avisos informativos de los campos automáticos que cambiaron."""
        fixed = {(c.header, c.field) for c in changes if c.manual}
        before = self._auto_values(original)
        after = self._auto_values(data)
        issues = []
        for key, new in after.items():
            old = before.get(key)
            if old is not None and old != new and key not in fixed:
                header, field = key
                issues.append(
                    Issue(
                        severity=Severity.INFO,
                        code="auto_recalculated",
                        message=f"{field} de {header} se recalculó: {old} → {new}.",
                        header=header,
                        field=field,
                    )
                )
        return issues

    @staticmethod
    def _auto_values(data: bytes) -> dict[tuple[str, str], int]:
        packet = _dissect(data)
        values = {
            (spec.key, field_spec.key): int(getattr(layer, field_spec.attr))
            for spec, layer, field_spec in _auto_fields(packet)
        }
        for _message, layer in _located(packet):
            payload = bytes(layer.load)
            for section in _message.parse(payload):
                for slot in section.slots:
                    if slot.mode is FieldMode.AUTO:
                        values[(section.key, slot.key)] = slot.read_int(payload)
        return values

    @staticmethod
    def _expected(data: bytes) -> Packet:
        """El mismo paquete con todos los campos automáticos recalculados."""
        packet = _dissect(data)
        _strip_padding(packet)
        options = _option_edits(packet)
        for _spec, layer, field_spec in _auto_fields(packet):
            layer.delfieldval(field_spec.attr)
        for edit in options:
            edit.store(set())
        _drop_caches(packet)
        return _dissect(bytes(packet))

    def _is_consistent(
        self, data: bytes, spec: HeaderSpec, field_spec: FieldSpec
    ) -> bool:
        packet = _dissect(data)
        expected = self._expected(data)
        layer, reference = _find(packet, spec), _find(expected, spec)
        if layer is None or reference is None:
            return True
        return getattr(layer, field_spec.attr) == getattr(reference, field_spec.attr)

    # --- Vista --------------------------------------------------------

    def _view(self, data: bytes) -> PacketView:
        packet = _dissect(data)
        expected = self._expected(data)
        by_layer: dict[LayerName, list[HeaderView]] = {n: [] for n in LayerName}
        option_edits = {id(edit.layer): edit for edit in _option_edits(packet)}
        for spec, layer in _present_headers(packet):
            view = self._header_view(data, packet, expected, spec, layer)
            by_layer[spec.layer].append(view)
            edit = option_edits.get(id(layer))
            if edit is not None:
                options = edit.spec
                payload = bytes(edit.data)
                view.addable = [
                    OptionChoice(kind=kind, label=options.names[kind])
                    for kind in options.available(payload, edit.sections)
                ]
                sections = _section_views(payload, edit.sections,
                                          view.offset + options.base, lambda _key: True)
                for section_view, section in zip(sections, edit.sections):
                    # el fin de lista y el relleno se rehacen solos
                    section_view.removable = (
                        not section.key.endswith("_pad")
                        and payload[section.offset] != 0
                    )
                by_layer[spec.layer].extend(sections)
        for message, layer in _located(packet):
            payload = bytes(layer.load)
            by_layer[message.layer].extend(
                _section_views(
                    payload,
                    message.parse(payload),
                    len(data) - len(layer),
                    lambda key, m=message, p=payload: m.is_consistent(p, key),
                )
            )
        layers = [LayerView(name=name, headers=by_layer[name]) for name in LayerName]
        return PacketView(layers=layers, hex=data.hex())

    def _header_view(
        self,
        data: bytes,
        packet: Packet,
        expected: Packet,
        spec: HeaderSpec,
        layer: Packet | None,
    ) -> HeaderView:
        reference = _find(expected, spec)
        fields: list[FieldView] = []
        for field_spec in spec.fields:
            if field_spec.when is not None and layer is not None:
                if not field_spec.when(packet):
                    continue
            mode = _effective_mode(field_spec, packet)
            value = (
                format_value(
                    field_spec.kind,
                    getattr(layer, field_spec.attr),
                    flag_bits=field_spec.flag_bits,
                )
                if layer is not None
                else ""
            )
            consistent = True
            if mode is FieldMode.AUTO and layer is not None and reference is not None:
                consistent = getattr(layer, field_spec.attr) == getattr(
                    reference, field_spec.attr
                )
            fields.append(
                FieldView(
                    key=field_spec.key,
                    label=field_spec.label,
                    kind=field_spec.kind,
                    mode=mode,
                    value=value,
                    consistent=consistent,
                    choices=list(field_spec.flag_bits),
                    # el mismo ancho con el que `parse_value` valida el campo
                    bits=(
                        (field_spec.bits or 8)
                        if field_spec.kind is FieldKind.UINT
                        else None
                    ),
                )
            )
        if layer is None:
            offset, length = len(data), 0
        else:
            length = len(layer) - len(layer.payload)
            offset = len(data) - len(layer)
            if spec.key == "payload":  # la carga abarca hasta donde termina IP
                length = len(layer.load)
        return HeaderView(
            key=spec.key, label=spec.label, offset=offset, length=length, fields=fields
        )


def _restructure(
    options: list[_OptionsEdit], changes: Sequence[FieldChange]
) -> list[Issue]:
    """Reparte las altas y bajas de opciones entre sus listas y las rehace.

    :returns: Los errores: una clave que no existe, una opción que no está
        en el catálogo, una lista mal formada o que ya no cabe.
    """
    errors: list[Issue] = []
    for change in changes:
        if change.action is ChangeAction.REMOVE:
            error = _plan_remove(options, change)
        elif change.action is ChangeAction.ADD:
            error = _plan_add(options, change)
        else:
            continue
        if error is not None:
            errors.append(error)
    if errors:
        return errors
    for edit in options:
        if edit.removed or edit.added:
            error = edit.restructure()
            if error is not None:
                errors.append(error)
    return errors


def _plan_remove(options: list[_OptionsEdit], change: FieldChange) -> Issue | None:
    for edit in options:
        section = next((s for s in edit.sections if s.key == change.header), None)
        if section is None:
            continue
        if section.key.endswith("_pad") or edit.data[section.offset] == 0:
            return _error("option_not_removable",
                          "El fin de lista y el relleno se rehacen solos.", change)
        if change.header not in edit.removed:
            edit.removed.append(change.header)
        return None
    return _missing_option(options, change)


def _plan_add(options: list[_OptionsEdit], change: FieldChange) -> Issue | None:
    for edit in options:
        spec = edit.spec
        suffix = change.header.removeprefix(spec.new_prefix)
        if suffix == change.header or not suffix.isdigit():
            continue
        try:
            kind = int(change.value)
        except (TypeError, ValueError):
            kind = None
        if kind not in spec.addable:
            names = ", ".join(spec.names[k] for k in spec.addable)
            return _error("option_not_addable",
                          f"A {spec.label} solo se le puede agregar: {names}.", change)
        if any(key == change.header for key, _kind in edit.added):
            return _error("duplicate_option",
                          f"Ya se agregó la opción «{change.header}».", change)
        edit.added.append((change.header, kind))
        return None
    return _missing_option(options, change)


def _missing_option(options: list[_OptionsEdit], change: FieldChange) -> Issue:
    """Error de una opción que no se encuentra: falta su encabezado o no existe."""
    for spec in HEADERS:
        if spec.options is not None and change.header.startswith(
            (spec.options.prefix, spec.options.new_prefix)
        ):
            return _error("header_missing",
                          f"El paquete no tiene la opción «{change.header}».", change)
    return _error("unknown_header", f"El encabezado «{change.header}» no existe.", change)


def _section_views(
    payload: bytes,
    sections: list[Section],
    base: int,
    is_consistent: Callable[[str], bool],
) -> list[HeaderView]:
    """Una vista por sección de unos bytes editados por posición.

    :param payload: Los bytes que describen las secciones (un mensaje o
        una lista de opciones).
    :param base: Posición de ``payload`` dentro de la trama.
    :param is_consistent: Si un campo automático vale lo que se calcularía.
    """
    views = []
    for section in sections:
        fields = [
            FieldView(
                key=slot.key,
                label=slot.label,
                kind=slot.kind,
                mode=slot.mode,
                value=slot.read(payload),
                consistent=slot.mode is not FieldMode.AUTO or is_consistent(slot.key),
                choices=list(slot.flag_bits),
                hint=slot.hint(payload),
                bits=slot.bits if slot.kind is FieldKind.UINT else None,
            )
            for slot in section.slots
        ]
        views.append(
            HeaderView(
                key=section.key,
                label=section.label,
                offset=base + section.offset,
                length=section.length,
                fields=fields,
            )
        )
    return views


def _inconsistent(
    header_label: str, field_label: str, header: str, field_key: str
) -> Issue:
    return Issue(
        severity=Severity.WARNING,
        code="auto_inconsistent",
        message=(
            f"{field_label} de {header_label} no es el valor que se "
            "calcularía; el paquete es incoherente."
        ),
        header=header,
        field=field_key,
    )


def _error(code: str, message: str, change: FieldChange) -> Issue:
    return Issue(
        severity=Severity.ERROR,
        code=code,
        message=message,
        header=change.header,
        field=change.field,
    )
