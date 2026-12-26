"""Analizador sintáctico del lenguaje de topologías.

Va **una instrucción por línea**, en cualquier orden, y ``#`` empieza un
comentario. Las palabras clave no distinguen mayúsculas ni acentos
(``topología`` y ``TOPOLOGIA`` valen igual); los nombres de los equipos sí
conservan cómo se escribieron.

Gramática (los corchetes marcan lo opcional)::

    topologia "Nombre"
    router|switch|hub|pc NOMBRE [NOMBRE ...]
    EQUIPO [PUERTO] -- EQUIPO [PUERTO]
    ip EQUIPO [PUERTO] DIRECCION/PREFIJO [gw PUERTA]
    ruta ROUTER RED/PREFIJO via SIGUIENTE_SALTO
    ROUTER ospf
    ROUTER multicast
    ROUTER igmp-join GRUPO [PUERTO]
    ROUTER msdp ROUTER

Aquí solo se revisa la **forma** de cada línea (que los números sean
direcciones, que los nombres sean válidos). Si un equipo existe, tiene ese
puerto o la IP cabe en la red, lo resuelve :mod:`.validator`, porque las
instrucciones pueden ir en cualquier orden.
"""

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from ipaddress import (
    AddressValueError,
    IPv4Address,
    IPv4Interface,
    NetmaskValueError,
)

from .catalog import DeviceKind
from .model import Issue, Severity

MAX_NAME_LENGTH = 20
MAX_TOPOLOGY_NAME_LENGTH = 60
_NAME = re.compile(rf"[A-Za-z][A-Za-z0-9_-]{{0,{MAX_NAME_LENGTH - 1}}}")
_QUOTED = re.compile(r'"([^"]*)"')

TOPOLOGY = "topologia"
IP = "ip"
ROUTE = "ruta"
VIA = "via"
GATEWAY = "gw"
LINK = "--"


class Feature:
    """Funciones de un router que se escriben después de su nombre."""

    OSPF = "ospf"
    MULTICAST = "multicast"
    IGMP_JOIN = "igmp-join"
    MSDP = "msdp"
    ALL = (OSPF, MULTICAST, IGMP_JOIN, MSDP)


#: Palabras que no pueden ser nombres de equipos (harían ambigua una línea).
RESERVED = frozenset(
    {TOPOLOGY, IP, ROUTE, VIA, GATEWAY, *DeviceKind, *Feature.ALL}
)
_STATEMENTS = (TOPOLOGY, IP, ROUTE, *DeviceKind)


@dataclass(frozen=True, slots=True)
class DeviceDecl:
    """``router R1``: declara un equipo."""

    name: str
    kind: DeviceKind
    line: int


@dataclass(frozen=True, slots=True)
class EndpointDecl:
    """Un extremo de un enlace como se escribió; el puerto puede faltar."""

    device: str
    port: str | None


@dataclass(frozen=True, slots=True)
class LinkDecl:
    """``R1 f0/0 -- R2 f0/0``: un cable."""

    a: EndpointDecl
    b: EndpointDecl
    line: int


@dataclass(frozen=True, slots=True)
class IpDecl:
    """``ip PC1 192.168.1.1/24 gw 192.168.1.254``."""

    device: str
    port: str | None
    address: IPv4Interface
    gateway: IPv4Address | None
    line: int


@dataclass(frozen=True, slots=True)
class RouteDecl:
    """``ruta R1 192.168.2.0/24 via 10.0.12.2``.

    :ivar network: La red tal como se escribió; puede traer bits de equipo
        (``192.168.2.1/24``), lo que la validación reporta.
    """

    device: str
    network: IPv4Interface
    next_hop: IPv4Address
    line: int


@dataclass(frozen=True, slots=True)
class FeatureDecl:
    """``R1 ospf`` o ``R1 multicast``."""

    device: str
    feature: str
    line: int


@dataclass(frozen=True, slots=True)
class JoinDecl:
    """``R2 igmp-join 239.1.1.1 [f0/0]``."""

    device: str
    group: IPv4Address
    port: str | None
    line: int


@dataclass(frozen=True, slots=True)
class MsdpDecl:
    """``R1 msdp R2``."""

    device: str
    peer: str
    line: int


@dataclass(slots=True)
class Script:
    """Todas las instrucciones de un texto, agrupadas por clase.

    :ivar name: Nombre de la topología, si se dio.
    :ivar name_line: Línea de ``topologia``.
    :ivar issues: Problemas de forma encontrados al leer.
    """

    name: str | None = None
    name_line: int | None = None
    devices: list[DeviceDecl] = field(default_factory=list)
    links: list[LinkDecl] = field(default_factory=list)
    ips: list[IpDecl] = field(default_factory=list)
    routes: list[RouteDecl] = field(default_factory=list)
    features: list[FeatureDecl] = field(default_factory=list)
    joins: list[JoinDecl] = field(default_factory=list)
    msdps: list[MsdpDecl] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


class SyntaxProblem(Exception):
    """Una línea mal formada; el mensaje dice cómo escribirla."""


def fold(word: str) -> str:
    """Minúsculas y sin acentos, para comparar palabras clave."""
    decomposed = unicodedata.normalize("NFD", word.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def parse(text: str) -> Script:
    """Lee el texto completo.

    Una línea con errores se reporta y se salta; las demás se siguen
    leyendo, para mostrar todos los problemas de una vez.

    :param text: El texto que escribió el alumno.
    :returns: Las instrucciones y los problemas de forma.
    """
    script = Script()
    for number, raw in enumerate(text.splitlines(), start=1):
        content = _strip_comment(raw).strip()
        if not content:
            continue
        try:
            _parse_line(script, content, number)
        except SyntaxProblem as problem:
            script.issues.append(Issue(Severity.ERROR, str(problem), number))
    return script


def _strip_comment(line: str) -> str:
    """Quita lo que sigue a ``#``, salvo dentro de comillas."""
    quoted = False
    for index, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        elif char == "#" and not quoted:
            return line[:index]
    return line


def _parse_line(script: Script, content: str, line: int) -> None:
    head, *rest = content.split(maxsplit=1)
    keyword = fold(head)
    if keyword == TOPOLOGY:
        _parse_topology_name(script, rest[0].strip() if rest else "", line)
        return

    # «R1--R2» se lee igual que «R1 -- R2».
    tokens = content.replace(LINK, f" {LINK} ").split()
    if keyword in DeviceKind:
        _parse_devices(script, DeviceKind(keyword), tokens[1:], line)
    elif keyword == IP:
        script.ips.append(_parse_ip(tokens[1:], line))
    elif keyword == ROUTE:
        script.routes.append(_parse_route(tokens[1:], line))
    elif LINK in tokens:
        script.links.append(_parse_link(tokens, line))
    else:
        _parse_feature(script, tokens, line)


def _parse_topology_name(script: Script, rest: str, line: int) -> None:
    if script.name_line is not None:
        raise SyntaxProblem(
            f"La topología ya tiene nombre (línea {script.name_line}); deja una sola línea «topologia»."
        )
    quoted = _QUOTED.fullmatch(rest)
    name = (quoted.group(1) if quoted else rest).strip()
    if not name:
        raise SyntaxProblem('Escribe el nombre de la topología: topologia "Mi red".')
    if len(name) > MAX_TOPOLOGY_NAME_LENGTH:
        raise SyntaxProblem(
            f"El nombre de la topología tiene más de {MAX_TOPOLOGY_NAME_LENGTH} caracteres."
        )
    script.name, script.name_line = name, line


def _parse_devices(script: Script, kind: DeviceKind, names: list[str], line: int) -> None:
    if not names:
        raise SyntaxProblem(f"Falta el nombre: «{kind} R1».")
    # Los nombres válidos se declaran aunque otro de la línea no lo sea, para
    # no provocar después avisos de «no está declarado».
    problems: list[str] = []
    for name in names:
        try:
            _check_name(name)
        except SyntaxProblem as problem:
            problems.append(str(problem))
        else:
            script.devices.append(DeviceDecl(name, kind, line))
    if problems:
        raise SyntaxProblem(" ".join(problems))


def _check_name(name: str) -> None:
    if fold(name) in RESERVED:
        raise SyntaxProblem(f"«{name}» es una palabra del lenguaje; usa otro nombre.")
    if not _NAME.fullmatch(name):
        raise SyntaxProblem(
            f"«{name}» no es un nombre válido: empieza con una letra y usa solo "
            f"letras, números, «-» o «_» (hasta {MAX_NAME_LENGTH})."
        )


def _parse_link(tokens: list[str], line: int) -> LinkDecl:
    usage = "Un enlace se escribe «R1 f0/0 -- R2 f0/0» (los puertos son opcionales)."
    if tokens.count(LINK) != 1:
        raise SyntaxProblem(f"Una línea solo puede tener un «--». {usage}")
    split = tokens.index(LINK)
    left, right = tokens[:split], tokens[split + 1 :]
    if not 1 <= len(left) <= 2 or not 1 <= len(right) <= 2:
        raise SyntaxProblem(usage)
    return LinkDecl(_endpoint(left), _endpoint(right), line)


def _endpoint(tokens: list[str]) -> EndpointDecl:
    _check_name(tokens[0])
    return EndpointDecl(tokens[0], tokens[1] if len(tokens) == 2 else None)


def _parse_ip(args: list[str], line: int) -> IpDecl:
    usage = "Se escribe «ip R1 f0/0 10.0.12.1/24» o «ip PC1 192.168.1.1/24 gw 192.168.1.254»."
    gateway: IPv4Address | None = None
    lowered = [fold(arg) for arg in args]
    if GATEWAY in lowered:
        at = lowered.index(GATEWAY)
        if at != len(args) - 2:
            raise SyntaxProblem(f"Después de «gw» va solo la puerta de enlace. {usage}")
        gateway = _address(args[at + 1], "puerta de enlace")
        args = args[:at]
    if len(args) not in (2, 3):
        raise SyntaxProblem(usage)
    _check_name(args[0])
    port = args[1] if len(args) == 3 else None
    return IpDecl(args[0], port, _interface(args[-1]), gateway, line)


def _parse_route(args: list[str], line: int) -> RouteDecl:
    usage = "Una ruta se escribe «ruta R1 192.168.2.0/24 via 10.0.12.2»."
    if len(args) != 4 or fold(args[2]) != VIA:
        raise SyntaxProblem(usage)
    _check_name(args[0])
    return RouteDecl(args[0], _interface(args[1]), _address(args[3], "siguiente salto"), line)


def _parse_feature(script: Script, tokens: list[str], line: int) -> None:
    device = tokens[0]
    if len(tokens) < 2:
        raise SyntaxProblem(_unknown_line(tokens))
    feature = fold(tokens[1])
    args = tokens[2:]
    match feature:
        case Feature.OSPF | Feature.MULTICAST:
            if args:
                raise SyntaxProblem(f"«{feature}» no lleva nada más: «{device} {feature}».")
            _check_name(device)
            script.features.append(FeatureDecl(device, feature, line))
        case Feature.IGMP_JOIN:
            if len(args) not in (1, 2):
                raise SyntaxProblem(f"Se escribe «{device} igmp-join 239.1.1.1 [puerto]».")
            _check_name(device)
            group = _address(args[0], "grupo")
            script.joins.append(JoinDecl(device, group, args[1] if len(args) == 2 else None, line))
        case Feature.MSDP:
            if len(args) != 1:
                raise SyntaxProblem(f"Se escribe «{device} msdp R2».")
            _check_name(device)
            _check_name(args[0])
            script.msdps.append(MsdpDecl(device, args[0], line))
        case _:
            raise SyntaxProblem(_unknown_line(tokens))


def _unknown_line(tokens: list[str]) -> str:
    """Explica una línea que no se entiende y, si parece una errata, sugiere."""
    first = fold(tokens[0])
    guess = difflib.get_close_matches(first, _STATEMENTS, n=1, cutoff=0.7)
    if guess:
        return f"No entiendo «{tokens[0]}». ¿Quisiste decir «{guess[0]}»?"
    if len(tokens) >= 2:
        second = fold(tokens[1])
        guess = difflib.get_close_matches(second, Feature.ALL, n=1, cutoff=0.6)
        if guess:
            return f"No entiendo «{tokens[1]}». ¿Quisiste decir «{guess[0]}»?"
    return (
        f"No entiendo «{' '.join(tokens)}». Una línea empieza con topologia, "
        "router, switch, hub, pc, ip o ruta; o es un enlace («R1 -- R2»); o un "
        "router y una función (ospf, multicast, igmp-join, msdp)."
    )


def _address(text: str, what: str) -> IPv4Address:
    try:
        return IPv4Address(text)
    except AddressValueError:
        raise SyntaxProblem(f"«{text}» no es una dirección IPv4 válida ({what}).") from None


def _interface(text: str) -> IPv4Interface:
    """Lee ``10.0.12.1/24``; exige el prefijo para que la máscara sea explícita."""
    if "/" not in text:
        raise SyntaxProblem(f"Falta el prefijo de «{text}»: escribe, por ejemplo, «{text}/24».")
    try:
        return IPv4Interface(text)
    except (AddressValueError, NetmaskValueError, ValueError):
        raise SyntaxProblem(
            f"«{text}» no es una dirección con prefijo válida, como «10.0.12.1/24»."
        ) from None

