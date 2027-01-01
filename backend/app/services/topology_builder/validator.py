"""Resolución y validación de una topología.

Convierte las instrucciones del :mod:`.parser` en una :class:`~.model.Topology`
y explica, línea por línea, lo que impide crearla (errores) o lo que no
funcionaría como el alumno espera (advertencias).

Pasos, en este orden porque cada uno usa lo anterior:

1. Equipos: nombres únicos (sin distinguir mayúsculas) y límites.
2. Enlaces: puertos existentes y libres. Primero se reservan los puertos
   escritos y después se asignan los omitidos, para que un enlace sin
   puerto no le gane el suyo a otro que sí lo escribió más abajo.
3. Segmentos: dominios de difusión calculados con **union-find (conjuntos
   disjuntos)**; un switch o hub une todo lo que tiene conectado. Un enlace
   que une dos partes que ya estaban unidas entre switches y hubs cierra un
   ciclo (los switches de GNS3 no corren STP).
4. Direcciones: formato, duplicados, misma red por segmento, interfaces de
   un router que se enciman y puertas de enlace.
5. Funciones de los routers: OSPF, multicast, rutas, IGMP y MSDP.
6. Alcance: con qué redes no tiene ruta cada router. Con OSPF, un router
   conoce las redes de los routers OSPF a los que llega por vecinos que
   comparten un segmento (búsqueda en anchura sobre ese grafo).
"""

from collections import deque
from collections.abc import Hashable
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from .catalog import CATALOG, DeviceKind
from .model import (
    Analysis,
    Device,
    Endpoint,
    Interface,
    Issue,
    Link,
    MsdpPeer,
    Segment,
    Severity,
    StaticRoute,
    Topology,
)
from .parser import EndpointDecl, Feature, IpDecl, LinkDecl, Script

DEFAULT_MAX_ROUTERS = 6
#: Tope de equipos de cualquier tipo, para que el lienzo siga legible.
MAX_DEVICES = 40
#: Prefijo más largo que deja espacio para dos equipos.
MAX_PREFIX = 30
MULTICAST_RANGE = IPv4Network("224.0.0.0/4")
#: 224.0.0.0/24 es de los protocolos de la red local (RFC 5771).
LOCAL_MULTICAST = IPv4Network("224.0.0.0/24")
#: Prefijo de la red que se sugiere a un segmento sin IP (192.168.<n>.0/24).
SUGGESTED_PREFIX = 24
_RESERVED = (IPv4Network("0.0.0.0/8"), IPv4Network("127.0.0.0/8"), IPv4Network("240.0.0.0/4"))


class UnionFind:
    """Conjuntos disjuntos con compresión de caminos (*path halving*).

    Cada elemento empieza en su propio conjunto; :meth:`union` junta dos.
    """

    def __init__(self) -> None:
        self._parent: dict[Hashable, Hashable] = {}

    def find(self, item: Hashable) -> Hashable:
        """Representante del conjunto de ``item`` (lo agrega si es nuevo)."""
        self._parent.setdefault(item, item)
        while (parent := self._parent[item]) != item:
            grandparent = self._parent[parent]
            self._parent[item] = grandparent
            item = grandparent
        return item

    def union(self, a: Hashable, b: Hashable) -> bool:
        """Junta los conjuntos de ``a`` y ``b``.

        :returns: ``False`` si ya estaban juntos.
        """
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False
        self._parent[root_b] = root_a
        return True


def validate(script: Script, max_routers: int = DEFAULT_MAX_ROUTERS) -> Analysis:
    """Resuelve y valida las instrucciones de un texto.

    :param script: Lo que leyó el analizador sintáctico.
    :param max_routers: Routers que admite una topología.
    :returns: La topología resuelta y todos los problemas, por línea.
    """
    return _Checker(script, max_routers).run()


class _Checker:
    """Un recorrido de validación; acumula la topología y los problemas."""

    def __init__(self, script: Script, max_routers: int) -> None:
        self.script = script
        self.max_routers = max_routers
        self.topology = Topology(name=script.name)
        self.issues: list[Issue] = list(script.issues)
        self._by_key: dict[str, Device] = {}
        self._segment_of: dict[Endpoint, Segment] = {}
        self._feature_lines: dict[tuple[str, str], int] = {}
        self._gateway_lines: dict[str, int] = {}

    def run(self) -> Analysis:
        self._declare()
        self._link()
        self._build_segments()
        self._assign_addresses()
        self._check_segments()
        self._check_overlaps()
        self._check_gateways()
        self._features()
        self._routes()
        self._joins()
        self._msdp()
        self._reachability()
        self._unlinked()
        issues = sorted(self.issues, key=lambda issue: issue.line or 0)
        return Analysis(self.topology, issues)

    # --- Utilidades ---------------------------------------------------

    def _report(self, severity: Severity, message: str, line: int | None) -> None:
        self.issues.append(Issue(severity, message, line))

    def _error(self, message: str, line: int | None) -> None:
        self._report(Severity.ERROR, message, line)

    def _warning(self, message: str, line: int | None) -> None:
        self._report(Severity.WARNING, message, line)

    def _info(self, message: str, line: int | None) -> None:
        self._report(Severity.INFO, message, line)

    def _device(self, name: str, line: int) -> Device | None:
        """Busca un equipo por nombre (sin distinguir mayúsculas)."""
        device = self._by_key.get(name.lower())
        if device is None:
            self._error(
                f"«{name}» no está declarado. Agrega una línea con su tipo: router, "
                f"switch, hub o pc (por ejemplo, «pc {name}»).",
                line,
            )
        return device

    def _router(self, name: str, line: int, what: str) -> Device | None:
        device = self._device(name, line)
        if device is not None and device.kind is not DeviceKind.ROUTER:
            self._error(f"Solo los routers usan «{what}»; «{device.name}» es {device.spec.label}.", line)
            return None
        return device

    @staticmethod
    def _where(device: Device, iface: Interface) -> str:
        return f"{device.name} {iface.spec.name}"

    def _owner(self, address: IPv4Address) -> tuple[Device, Interface] | None:
        for device in self.topology.devices.values():
            for iface in device.addressed():
                if iface.address is not None and iface.address.ip == address:
                    return device, iface
        return None

    # --- 1. Equipos ---------------------------------------------------

    def _declare(self) -> None:
        routers = 0
        for decl in self.script.devices:
            key = decl.name.lower()
            if (previous := self._by_key.get(key)) is not None:
                self._error(f"«{decl.name}» ya se declaró en la línea {previous.line}.", decl.line)
                continue
            if len(self._by_key) == MAX_DEVICES:
                self._error(f"Una topología admite hasta {MAX_DEVICES} equipos.", decl.line)
                continue
            if decl.kind is DeviceKind.ROUTER:
                routers += 1
                if routers == self.max_routers + 1:
                    self._error(
                        f"Una topología admite hasta {self.max_routers} routers: cada "
                        "c7200 ocupa 512 MB de RAM en la GNS3 VM.",
                        decl.line,
                    )
            spec = CATALOG[decl.kind]
            device = Device(
                name=decl.name,
                spec=spec,
                line=decl.line,
                interfaces={port.name: Interface(port) for port in spec.ports},
            )
            self._by_key[key] = device
            self.topology.devices[decl.name] = device
        if not self.topology.devices and not self.issues:
            self._error("La topología no tiene equipos. Declara uno, por ejemplo «router R1».", None)

    # --- 2. Enlaces ---------------------------------------------------

    def _link(self) -> None:
        reserved: dict[tuple[str, str], int] = {}
        pending: list[tuple[LinkDecl, Device, Interface | None, Device, Interface | None]] = []
        for decl in self.script.links:
            ends = [self._device(end.device, decl.line) for end in (decl.a, decl.b)]
            if ends[0] is None or ends[1] is None:
                continue
            device_a, device_b = ends
            if device_a is device_b:
                self._error(f"Un enlace no puede unir a «{device_a.name}» consigo mismo.", decl.line)
                continue
            iface_a = self._explicit_port(device_a, decl.a, decl.line)
            iface_b = self._explicit_port(device_b, decl.b, decl.line)
            if iface_a is False or iface_b is False:
                continue
            taken = [
                (device, iface)
                for device, iface in ((device_a, iface_a), (device_b, iface_b))
                if iface is not None and (device.name, iface.spec.name) in reserved
            ]
            for device, iface in taken:
                line = reserved[(device.name, iface.spec.name)]
                self._error(
                    f"El puerto {iface.spec.name} de «{device.name}» ya está conectado (línea {line}).",
                    decl.line,
                )
            if taken:
                continue
            for device, iface in ((device_a, iface_a), (device_b, iface_b)):
                if iface is not None:
                    reserved[(device.name, iface.spec.name)] = decl.line
            pending.append((decl, device_a, iface_a, device_b, iface_b))

        for decl, device_a, iface_a, device_b, iface_b in pending:
            iface_a = iface_a or self._free_port(device_a, reserved, decl.line)
            iface_b = iface_b or self._free_port(device_b, reserved, decl.line)
            if iface_a is None or iface_b is None:
                continue
            link = Link(
                Endpoint(device_a.name, iface_a.spec.name),
                Endpoint(device_b.name, iface_b.spec.name),
                decl.line,
            )
            iface_a.link = iface_b.link = link
            self.topology.links.append(link)

    def _explicit_port(
        self, device: Device, end: EndpointDecl, line: int
    ) -> Interface | None | bool:
        """El puerto escrito; ``None`` si se omitió y ``False`` si no existe."""
        if end.port is None:
            return None
        port = device.spec.find_port(end.port)
        if port is None:
            self._error(
                f"«{device.name}» no tiene el puerto «{end.port}». "
                f"Sus puertos son: {device.spec.port_names()}.",
                line,
            )
            return False
        return device.interfaces[port.name]

    def _free_port(
        self, device: Device, reserved: dict[tuple[str, str], int], line: int
    ) -> Interface | None:
        for iface in device.interfaces.values():
            if (device.name, iface.spec.name) not in reserved:
                reserved[(device.name, iface.spec.name)] = line
                return iface
        self._error(
            f"«{device.name}» ya no tiene puertos libres: {device.spec.port_names()} "
            "ya están conectados.",
            line,
        )
        return None

    # --- 3. Segmentos -------------------------------------------------

    def _key(self, end: Endpoint) -> Hashable:
        device = self.topology.devices[end.device]
        if device.spec.is_layer2:
            return ("device", device.name)
        return ("port", end.device, end.port)

    def _build_segments(self) -> None:
        sets = UnionFind()
        for link in self.topology.links:
            key_a, key_b = self._key(link.a), self._key(link.b)
            joined = sets.union(key_a, key_b)
            if not joined and key_a[0] == key_b[0] == "device":
                self._error(
                    "Este enlace cierra un ciclo entre switches o hubs. En GNS3 no "
                    "corren STP, así que las tramas de difusión darían vueltas sin fin; "
                    "quita un enlace del ciclo.",
                    link.line,
                )
        by_root: dict[Hashable, Segment] = {}
        for device in self.topology.devices.values():
            if device.spec.is_layer2:
                continue
            for iface in device.interfaces.values():
                if iface.link is None:
                    continue
                end = Endpoint(device.name, iface.spec.name)
                root = sets.find(self._key(end))
                segment = by_root.get(root)
                if segment is None:
                    segment = by_root[root] = Segment(members=[])
                    self.topology.segments.append(segment)
                segment.members.append(end)
                self._segment_of[end] = segment

    # --- 4. Direcciones -----------------------------------------------

    def _assign_addresses(self) -> None:
        owners: dict[IPv4Address, tuple[str, int]] = {}
        for decl in self.script.ips:
            device = self._device(decl.device, decl.line)
            if device is None:
                continue
            if device.spec.is_layer2:
                self._error(
                    f"«{device.name}» es {device.spec.label}: los switches y hubs no "
                    "llevan IP porque trabajan en la capa de enlace.",
                    decl.line,
                )
                continue
            iface = self._ip_port(device, decl.port, decl.address, decl.line)
            if iface is None:
                continue
            where = self._where(device, iface)
            if iface.address is not None:
                self._error(
                    f"{where} ya tiene la IP {iface.address} (línea {iface.address_line}).",
                    decl.line,
                )
                continue
            if (problem := _host_problem(decl.address)) is not None:
                self._error(problem, decl.line)
                continue
            if (owner := owners.get(decl.address.ip)) is not None:
                self._error(
                    f"La IP {decl.address.ip} ya es de {owner[0]} (línea {owner[1]}).", decl.line
                )
                continue
            if decl.gateway is not None and not self._gateway(device, decl, where):
                continue
            iface.address, iface.address_line = decl.address, decl.line
            owners[decl.address.ip] = (where, decl.line)
            if iface.link is None:
                self._warning(f"{where} tiene IP pero no está conectado a nada.", decl.line)

    def _ip_port(
        self, device: Device, port_text: str | None, address: IPv4Interface, line: int
    ) -> Interface | None:
        if port_text is None:
            if len(device.interfaces) == 1:
                return next(iter(device.interfaces.values()))
            self._error(
                f"Indica el puerto de «{device.name}»: «ip {device.name} "
                f"{device.spec.ports[0].name} {address}».",
                line,
            )
            return None
        port = device.spec.find_port(port_text)
        if port is None:
            self._error(
                f"«{device.name}» no tiene el puerto «{port_text}». "
                f"Sus puertos son: {device.spec.port_names()}.",
                line,
            )
            return None
        return device.interfaces[port.name]

    def _gateway(self, device: Device, decl: IpDecl, where: str) -> bool:
        gateway = decl.gateway
        assert gateway is not None
        if device.kind is not DeviceKind.PC:
            self._error(
                "Solo las PC llevan «gw». Un router sale de sus redes con «ruta» u «ospf».",
                decl.line,
            )
            return False
        network = decl.address.network
        if gateway == decl.address.ip:
            self._error("La puerta de enlace no puede ser la IP de la misma PC.", decl.line)
            return False
        if gateway not in network or gateway in (network.network_address, network.broadcast_address):
            self._error(
                f"La puerta de enlace {gateway} no es un equipo de la red {network} de {where}.",
                decl.line,
            )
            return False
        device.gateway = gateway
        self._gateway_lines[device.name] = decl.line
        return True

    def _check_segments(self) -> None:
        # Primero la red de todos los segmentos: la sugerencia para una PC
        # sin IP debe evitar las redes de los demás.
        for segment in self.topology.segments:
            addressed: list[tuple[int, Device, Interface]] = []
            for end in segment.members:
                device = self.topology.devices[end.device]
                iface = device.interfaces[end.port]
                if iface.address is not None and iface.address_line is not None:
                    addressed.append((iface.address_line, device, iface))
            addressed.sort(key=lambda item: item[0])
            if not addressed:
                continue
            _, first_device, first = addressed[0]
            assert first.address is not None
            segment.network = first.address.network
            for line, device, iface in addressed[1:]:
                assert iface.address is not None
                if iface.address.network != segment.network:
                    self._error(
                        f"{self._where(device, iface)} ({iface.address}) comparte segmento "
                        f"con {self._where(first_device, first)} ({first.address}) pero "
                        f"está en otra red. Usa una IP de {segment.network}.",
                        line,
                    )

        suggestions = _Suggestions(self.topology)
        for segment in self.topology.segments:
            for end in segment.members:
                device = self.topology.devices[end.device]
                iface = device.interfaces[end.port]
                if iface.address is not None:
                    continue
                if device.kind is DeviceKind.PC:
                    self._warning(
                        f"«{device.name}» no tiene IP; agrégala con "
                        f"{suggestions.for_pc(device, segment)}.",
                        device.line,
                    )
                elif iface.link is not None:
                    self._info(
                        f"{self._where(device, iface)} está conectado pero no tiene IP.",
                        iface.link.line,
                    )

    def _check_overlaps(self) -> None:
        # Interfaces de un mismo router: IOS rechaza redes que se enciman.
        for device in self.topology.devices.values():
            seen: list[Interface] = []
            for iface in sorted(device.addressed(), key=lambda item: item.address_line or 0):
                assert iface.address is not None
                clash = next(
                    (
                        other
                        for other in seen
                        if other.address is not None
                        and other.address.network.overlaps(iface.address.network)
                    ),
                    None,
                )
                if clash is not None and device.kind is DeviceKind.ROUTER:
                    self._error(
                        f"{self._where(device, iface)} ({iface.address}) se encima con la "
                        f"red de {clash.spec.name} ({clash.address}); IOS no acepta dos "
                        "interfaces en la misma red.",
                        iface.address_line,
                    )
                seen.append(iface)

        # La misma red en segmentos distintos.
        with_network = [segment for segment in self.topology.segments if segment.network]
        for index, segment in enumerate(with_network):
            for other in with_network[:index]:
                assert segment.network is not None and other.network is not None
                if segment.network.overlaps(other.network):
                    self._warning(
                        f"La red {segment.network} se usa en dos segmentos distintos "
                        f"(el de {_names(segment)} y el de {_names(other)}): los routers "
                        "no sabrán por cuál mandar los paquetes.",
                        self._first_address_line(segment),
                    )
                    break

    def _first_address_line(self, segment: Segment) -> int | None:
        lines = [
            iface.address_line
            for end in segment.members
            if (iface := self.topology.devices[end.device].interfaces[end.port]).address_line
        ]
        return min(lines, default=None)

    def _check_gateways(self) -> None:
        for name, line in self._gateway_lines.items():
            device = self.topology.devices[name]
            iface = next(iter(device.interfaces.values()))
            segment = self._segment_of.get(Endpoint(device.name, iface.spec.name))
            routers = [] if segment is None else [
                self.topology.devices[end.device].interfaces[end.port]
                for end in segment.members
                if self.topology.devices[end.device].kind is DeviceKind.ROUTER
            ]
            if not any(r.address is not None and r.address.ip == device.gateway for r in routers):
                self._warning(
                    f"Ningún router del segmento de «{device.name}» tiene la IP "
                    f"{device.gateway}: sus paquetes hacia otras redes se perderán.",
                    line,
                )

    # --- 5. Funciones de los routers ----------------------------------

    def _features(self) -> None:
        for decl in self.script.features:
            device = self._router(decl.device, decl.line, decl.feature)
            if device is None:
                continue
            key = (device.name, decl.feature)
            if (previous := self._feature_lines.get(key)) is not None:
                self._warning(f"«{device.name}» ya tiene «{decl.feature}» (línea {previous}).", decl.line)
                continue
            self._feature_lines[key] = decl.line
            if decl.feature == Feature.OSPF:
                device.ospf = True
            else:
                device.multicast = True
            if not device.addressed():
                self._warning(
                    f"«{device.name}» no tiene interfaces con IP: «{decl.feature}» no tendrá "
                    "dónde funcionar.",
                    decl.line,
                )

    def _routes(self) -> None:
        for decl in self.script.routes:
            device = self._router(decl.device, decl.line, "ruta")
            if device is None:
                continue
            network = decl.network.network
            if decl.network.ip != network.network_address:
                self._error(f"Escribe la red, no un equipo: «{network}».", decl.line)
                continue
            connected = [iface.address for iface in device.addressed() if iface.address]
            if any(address.ip == decl.next_hop for address in connected):
                self._error(f"El siguiente salto {decl.next_hop} es de «{device.name}» mismo.", decl.line)
                continue
            if not any(decl.next_hop in address.network for address in connected):
                nets = ", ".join(str(address.network) for address in connected) or "ninguna"
                self._error(
                    f"El siguiente salto {decl.next_hop} no está en una red conectada a "
                    f"«{device.name}» (las suyas: {nets}).",
                    decl.line,
                )
                continue
            if any(address.network == network for address in connected):
                self._warning(f"«{device.name}» ya está conectado a {network}: la ruta sobra.", decl.line)
            if self._owner(decl.next_hop) is None:
                self._warning(f"Ningún equipo tiene la IP {decl.next_hop} (siguiente salto).", decl.line)
            device.routes.append(StaticRoute(network, decl.next_hop, decl.line))

    def _joins(self) -> None:
        for decl in self.script.joins:
            device = self._router(decl.device, decl.line, "igmp-join")
            if device is None:
                continue
            if decl.group not in MULTICAST_RANGE:
                self._error(
                    f"{decl.group} no es un grupo multicast (van de 224.0.0.0 a 239.255.255.255).",
                    decl.line,
                )
                continue
            if decl.group in LOCAL_MULTICAST:
                self._error(
                    "Los grupos 224.0.0.x están reservados para los protocolos de la red "
                    "local; usa, por ejemplo, 239.1.1.1.",
                    decl.line,
                )
                continue
            iface = self._join_port(device, decl.port, decl.line)
            if iface is None:
                continue
            if decl.group in iface.igmp_groups:
                self._warning(
                    f"{self._where(device, iface)} ya se une a {decl.group}.", decl.line
                )
                continue
            iface.igmp_groups.append(decl.group)
            if not device.multicast:
                self._warning(
                    f"Agrega «{device.name} multicast» para que el router enrute el grupo con PIM.",
                    decl.line,
                )

    def _join_port(self, device: Device, port_text: str | None, line: int) -> Interface | None:
        if port_text is None:
            addressed = device.addressed()
            if not addressed:
                self._error(f"«{device.name}» no tiene interfaces con IP para unirse al grupo.", line)
                return None
            return addressed[0]
        port = device.spec.find_port(port_text)
        if port is None:
            self._error(
                f"«{device.name}» no tiene el puerto «{port_text}». "
                f"Sus puertos son: {device.spec.port_names()}.",
                line,
            )
            return None
        iface = device.interfaces[port.name]
        if iface.address is None:
            self._error(
                f"{self._where(device, iface)} no tiene IP: el router se une al grupo desde "
                "una interfaz con IP.",
                line,
            )
            return None
        return iface

    def _msdp(self) -> None:
        pairs: dict[frozenset[str], int] = {}
        for decl in self.script.msdps:
            device = self._router(decl.device, decl.line, "msdp")
            peer = self._router(decl.peer, decl.line, "msdp")
            if device is None or peer is None:
                continue
            if device is peer:
                self._error(f"«{device.name}» no puede ser par MSDP de sí mismo.", decl.line)
                continue
            pair = frozenset((device.name, peer.name))
            if (previous := pairs.get(pair)) is not None:
                self._warning(
                    f"«{device.name}» y «{peer.name}» ya son pares MSDP (línea {previous}).",
                    decl.line,
                )
                continue
            missing = [d.name for d in (device, peer) if not d.multicast]
            if missing:
                self._error(
                    "MSDP une dominios multicast: agrega "
                    + " y ".join(f"«{name} multicast»" for name in missing)
                    + ".",
                    decl.line,
                )
                continue
            shared = self._shared_network(device, peer)
            if shared is None:
                self._error(
                    f"«{device.name}» y «{peer.name}» no comparten una red: aquí MSDP solo se "
                    "configura entre routers conectados directamente.",
                    decl.line,
                )
                continue
            own, theirs = shared
            assert own.address is not None and theirs.address is not None
            device.msdp_peers.append(MsdpPeer(peer.name, theirs.address.ip, own.spec))
            peer.msdp_peers.append(MsdpPeer(device.name, own.address.ip, theirs.spec))
            pairs[pair] = decl.line

    def _shared_network(self, device: Device, peer: Device) -> tuple[Interface, Interface] | None:
        """Primer par de interfaces con IP de los dos routers en un mismo segmento."""
        for own in device.addressed():
            segment = self._segment_of.get(Endpoint(device.name, own.spec.name))
            if segment is None:
                continue
            for end in segment.members:
                if end.device == peer.name:
                    theirs = peer.interfaces[end.port]
                    if theirs.address is not None:
                        return own, theirs
        return None

    # --- 6. Alcance ---------------------------------------------------

    def _reachability(self) -> None:
        networks = [segment.network for segment in self.topology.segments if segment.network]
        if len(networks) < 2:
            return
        routers = [d for d in self.topology.devices.values() if d.kind is DeviceKind.ROUTER]
        connected = {
            router.name: {iface.address.network for iface in router.addressed() if iface.address}
            for router in routers
        }
        neighbours = self._ospf_neighbours(routers)
        for router in routers:
            if not connected[router.name]:
                continue
            known = set(connected[router.name])
            if router.ospf:
                for reached in _reachable(router.name, neighbours):
                    known |= connected[reached]
            for route in router.routes:
                known |= {net for net in networks if net.subnet_of(route.network)}
            missing = [str(net) for net in networks if net not in known]
            if missing:
                self._warning(
                    f"«{router.name}» no tiene ruta hacia {', '.join(missing)}. Agrega "
                    f"«{router.name} ospf» (también en los demás routers) o una «ruta».",
                    router.line,
                )
        for device in self.topology.devices.values():
            if device.kind is not DeviceKind.PC or device.gateway is not None:
                continue
            own = [iface.address.network for iface in device.addressed() if iface.address]
            if own:
                self._info(
                    f"«{device.name}» no tiene «gw»: solo llega a equipos de {own[0]}.",
                    device.line,
                )

    def _ospf_neighbours(self, routers: list[Device]) -> dict[str, set[str]]:
        """Vecinos OSPF: routers con OSPF que comparten un segmento, ambos con IP."""
        neighbours: dict[str, set[str]] = {router.name: set() for router in routers if router.ospf}
        for segment in self.topology.segments:
            present = {
                end.device
                for end in segment.members
                if end.device in neighbours
                and self.topology.devices[end.device].interfaces[end.port].address is not None
            }
            for name in present:
                neighbours[name] |= present - {name}
        return neighbours

    def _unlinked(self) -> None:
        for device in self.topology.devices.values():
            if all(iface.link is None for iface in device.interfaces.values()):
                self._warning(f"«{device.name}» no está conectado a nada.", device.line)


def _reachable(start: str, neighbours: dict[str, set[str]]) -> set[str]:
    """Routers a los que se llega desde ``start`` (búsqueda en anchura)."""
    seen = {start}
    queue = deque([start])
    while queue:
        for nxt in neighbours.get(queue.popleft(), ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


@dataclass(slots=True)
class _SegmentPlan:
    """Lo que se propone para un segmento con alguna PC sin IP.

    :ivar network: Red del segmento, o ``None`` si no quedó ninguna libre.
    :ivar gateway: IP del router del segmento, si lo hay.
    :ivar router_hint: Texto que propone la IP del router, si este tampoco
        la tiene (p. ej. «R1 f0/0 192.168.1.1/24»).
    """

    network: IPv4Network | None
    gateway: IPv4Address | None = None
    router_hint: str | None = None


class _Suggestions:
    """Propone direcciones libres a las PC que no tienen IP.

    Para cada segmento usa su red, la de su primera interfaz con IP; si
    ninguna tiene, la primera ``192.168.<n>.0/24`` que no se encime con las
    redes de la topología. Dentro de la red toma la primera dirección de
    equipo que nadie usa, en orden. Si el segmento tiene un router, la
    puerta de enlace es su IP; si el router tampoco tiene, se le propone
    primero la suya (la ``.1`` de una red nueva) para que la PC la use como
    puerta de enlace. Lo propuesto se reserva: dos PC no reciben la misma
    dirección ni dos segmentos la misma red.

    :param topology: Topología con las direcciones ya asignadas.
    """

    def __init__(self, topology: Topology) -> None:
        self._topology = topology
        self._taken: set[IPv4Address] = set()
        self._networks: list[IPv4Network] = []
        for device in topology.devices.values():
            for iface in device.addressed():
                assert iface.address is not None
                self._taken.add(iface.address.ip)
                self._networks.append(iface.address.network)
        self._plans: dict[int, _SegmentPlan] = {}

    def for_pc(self, device: Device, segment: Segment) -> str:
        """Instrucción ``ip`` sugerida para ``device``, entre comillas.

        :param device: PC sin IP.
        :param segment: Segmento al que está conectada.
        :returns: Por ejemplo «ip PC1 192.168.1.2/24 gw 192.168.1.1», más la
            IP que le falta al router, si es el caso.
        """
        plan = self._plan(segment)
        host = self._reserve(plan.network) if plan.network is not None else None
        if plan.network is None or host is None:
            return f"«ip {device.name} <IP>/<prefijo>»"
        text = f"«ip {device.name} {host}/{plan.network.prefixlen}"
        if plan.gateway is not None:
            text += f" gw {plan.gateway}"
        text += "»"
        if plan.router_hint is not None:
            text += f" (y al router, «ip {plan.router_hint}»)"
        return text

    def _plan(self, segment: Segment) -> _SegmentPlan:
        plan = self._plans.get(id(segment))
        if plan is not None:
            return plan
        network = segment.network or self._free_network()
        plan = self._plans[id(segment)] = _SegmentPlan(network)
        if network is None:
            return plan
        routers = [
            (end, self._topology.devices[end.device].interfaces[end.port])
            for end in segment.members
            if self._topology.devices[end.device].kind is DeviceKind.ROUTER
        ]
        with_ip = [iface for _, iface in routers if iface.address is not None]
        if with_ip:
            assert with_ip[0].address is not None
            plan.gateway = with_ip[0].address.ip
        elif routers:
            end, _ = routers[0]
            plan.gateway = self._reserve(network)
            if plan.gateway is not None:
                plan.router_hint = (
                    f"{end.device} {end.port} {plan.gateway}/{network.prefixlen}"
                )
        return plan

    def _reserve(self, network: IPv4Network) -> IPv4Address | None:
        """Primera dirección de equipo libre de ``network``, ya reservada."""
        for host in network.hosts():
            if host not in self._taken:
                self._taken.add(host)
                return host
        return None

    def _free_network(self) -> IPv4Network | None:
        """Primera ``192.168.<n>.0/24`` que no se encima con otra, ya reservada."""
        for third in range(1, 256):
            candidate = IPv4Network(f"192.168.{third}.0/{SUGGESTED_PREFIX}")
            if not any(candidate.overlaps(used) for used in self._networks):
                self._networks.append(candidate)
                return candidate
        return None


def _names(segment: Segment) -> str:
    return ", ".join(f"{end.device} {end.port}" for end in segment.members[:3])


def _host_problem(address: IPv4Interface) -> str | None:
    """Por qué una dirección no sirve para un equipo, o ``None`` si sirve."""
    ip, network = address.ip, address.network
    if network.prefixlen == 0 or network.prefixlen > MAX_PREFIX:
        return (
            f"Usa un prefijo entre /1 y /{MAX_PREFIX}: con /{network.prefixlen} "
            "no caben dos equipos en la red."
        )
    if ip.is_multicast:
        return f"{ip} es una dirección multicast; un equipo necesita una dirección unicast."
    if any(ip in reserved for reserved in _RESERVED):
        return f"{ip} está reservada; no se asigna a un equipo."
    hosts = f"usa una entre {network.network_address + 1} y {network.broadcast_address - 1}"
    if ip == network.network_address:
        return f"{ip} es la dirección de red de {network}; {hosts}."
    if ip == network.broadcast_address:
        return f"{ip} es la dirección de difusión de {network}; {hosts}."
    return None
