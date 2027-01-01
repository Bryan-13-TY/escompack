"""Pruebas del constructor de topologías: lenguaje, validación, configs y API."""

from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1.routers.topology_builder import router_topology_builder
from app.core.config import AppSettings, get_app_settings
from app.services.topology_builder import CATALOG, DeviceKind, Severity, analyze
from app.services.topology_builder.configs import pc_script, router_config
from app.services.topology_builder.layout import EDGE_LENGTH
from app.services.topology_builder.parser import parse
from app.services.topology_builder.validator import UnionFind

EXAMPLE = """\
topologia "Multicast con dos LAN"

router R1
router R2
switch SW1
pc PC1
pc PC2

# Enlaces
R1 f0/0 -- R2 f0/0
R1 f1/0 -- SW1 e0
PC1 e0  -- SW1 e1
R2 f1/0 -- PC2 e0

ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24
ip R1 f1/0 192.168.1.254/24
ip R2 f1/0 192.168.2.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
ip PC2 192.168.2.1/24 gw 192.168.2.254

R1 ospf
R2 ospf
R1 multicast
R2 multicast
R2 igmp-join 239.1.1.1
R1 msdp R2
"""

TWO_PCS = """\
pc PC1 PC2
PC1 -- PC2
ip PC1 192.168.1.1/24
ip PC2 192.168.1.2/24
"""


def _messages(text: str, severity: Severity | None = None) -> list[tuple[int | None, str]]:
    return [
        (issue.line, issue.message)
        for issue in analyze(text).issues
        if severity is None or issue.severity is severity
    ]


def _errors(text: str) -> list[tuple[int | None, str]]:
    return _messages(text, Severity.ERROR)


def _has(issues: list[tuple[int | None, str]], line: int | None, fragment: str) -> bool:
    return any(found == line and fragment in message for found, message in issues)


# --- Catálogo -------------------------------------------------------------

def test_router_ports_follow_the_installed_c7200() -> None:
    router = CATALOG[DeviceKind.ROUTER]
    assert [(p.name, p.adapter, p.port) for p in router.ports] == [
        ("f0/0", 0, 0), ("f1/0", 1, 0), ("f1/1", 1, 1), ("f2/0", 2, 0), ("f2/1", 2, 1),
    ]
    assert router.ports[3].long_name == "FastEthernet2/0"


@pytest.mark.parametrize("text", ["f1/1", "Fa1/1", "FastEthernet1/1", "FASTETHERNET1/1", " f1/1 "])
def test_router_port_spellings(text: str) -> None:
    assert CATALOG[DeviceKind.ROUTER].find_port(text).name == "f1/1"


@pytest.mark.parametrize("text", ["f3/0", "e0", "f0/1", "f1", "x"])
def test_router_rejects_missing_ports(text: str) -> None:
    assert CATALOG[DeviceKind.ROUTER].find_port(text) is None


def test_switch_hub_and_pc_ports() -> None:
    assert len(CATALOG[DeviceKind.SWITCH].ports) == 8
    assert CATALOG[DeviceKind.HUB].find_port("Ethernet7").name == "e7"
    assert CATALOG[DeviceKind.PC].find_port("eth0").name == "e0"
    assert CATALOG[DeviceKind.PC].find_port("e1") is None


# --- Analizador sintáctico ------------------------------------------------

def test_parse_example() -> None:
    script = parse(EXAMPLE)
    assert script.issues == []
    assert script.name == "Multicast con dos LAN"
    assert [d.name for d in script.devices] == ["R1", "R2", "SW1", "PC1", "PC2"]
    assert len(script.links) == 4
    assert script.ips[4].gateway is not None
    assert [(f.device, f.feature) for f in script.features] == [
        ("R1", "ospf"), ("R2", "ospf"), ("R1", "multicast"), ("R2", "multicast"),
    ]
    assert script.joins[0].port is None
    assert script.msdps[0].peer == "R2"


def test_keywords_ignore_case_and_accents() -> None:
    script = parse('TOPOLOGÍA "Red"\nRouter R1\nPC pc1\nR1 OSPF\nRuta R1 0.0.0.0/0 VÍA 10.0.0.2')
    assert script.issues == []
    assert script.name == "Red"
    assert [d.kind for d in script.devices] == [DeviceKind.ROUTER, DeviceKind.PC]
    assert script.features[0].feature == "ospf"
    assert len(script.routes) == 1


def test_comments_blank_lines_and_unquoted_name() -> None:
    script = parse("# solo comentario\n\ntopologia Mi red # nombre\nrouter R1 # el router\n")
    assert script.issues == []
    assert script.name == "Mi red"
    assert script.devices[0].line == 4


def test_hash_inside_quotes_is_kept() -> None:
    assert parse('topologia "Red #1"').name == "Red #1"


def test_link_without_spaces_and_ports() -> None:
    script = parse("R1--R2\nR1 f0/0--SW1")
    assert script.issues == []
    assert (script.links[0].a.port, script.links[0].b.port) == (None, None)
    assert script.links[1].a.port == "f0/0"


def test_several_names_in_one_declaration() -> None:
    assert [d.name for d in parse("pc PC1 PC2 PC3").devices] == ["PC1", "PC2", "PC3"]


def test_bad_name_still_declares_the_good_ones() -> None:
    script = parse("pc PC1 ip 9x")
    assert [d.name for d in script.devices] == ["PC1"]
    assert "palabra del lenguaje" in script.issues[0].message
    assert "no es un nombre válido" in script.issues[0].message


@pytest.mark.parametrize(
    ("line", "fragment"),
    [
        ("ruter R1", "¿Quisiste decir «router»?"),
        ("R1 osfp", "¿Quisiste decir «ospf»?"),
        ("R1 vuela", "No entiendo «R1 vuela»"),
        ("R1", "No entiendo «R1»"),
        ("router", "Falta el nombre"),
        ("R1 -- R2 -- R3", "solo puede tener un «--»"),
        ("R1 f0/0 x -- R2", "Un enlace se escribe"),
        ("ip R1 f0/0 10.0.0.1", "Falta el prefijo"),
        ("ip R1 f0/0 10.0.0.300/24", "no es una dirección con prefijo válida"),
        ("ip PC1 10.0.0.1/24 gw 10.0.0", "no es una dirección IPv4 válida"),
        ("ip PC1 10.0.0.1/24 gw", "Después de «gw»"),
        ("ip PC1", "Se escribe «ip R1"),
        ("ruta R1 10.0.0.0/8 10.0.0.1", "Una ruta se escribe"),
        ("R1 ospf area0", "no lleva nada más"),
        ("R1 igmp-join", "igmp-join 239.1.1.1"),
        ("R1 msdp", "msdp R2"),
        ('topologia ""', "Escribe el nombre"),
        ("topologia " + "x" * 61, "más de 60"),
    ],
)
def test_syntax_errors(line: str, fragment: str) -> None:
    script = parse(line)
    assert len(script.issues) == 1
    assert script.issues[0].line == 1
    assert script.issues[0].severity is Severity.ERROR
    assert fragment in script.issues[0].message


def test_second_topology_line_is_an_error() -> None:
    script = parse('topologia "A"\ntopologia "B"')
    assert script.name == "A"
    assert "ya tiene nombre (línea 1)" in script.issues[0].message


def test_bad_lines_do_not_stop_the_rest() -> None:
    script = parse("ruter R1\nrouter R2\nR2 osfp\npc PC1")
    assert [issue.line for issue in script.issues] == [1, 3]
    assert [d.name for d in script.devices] == ["R2", "PC1"]


# --- Union-find -----------------------------------------------------------

def test_union_find() -> None:
    sets = UnionFind()
    assert sets.union("a", "b")
    assert sets.union("c", "d")
    assert sets.find("a") != sets.find("c")
    assert sets.union("b", "d")
    assert not sets.union("a", "c")
    assert len({sets.find(item) for item in "abcd"}) == 1
    assert sets.find("e") == "e"


# --- Validación: topología correcta ---------------------------------------

def test_example_is_valid() -> None:
    analysis = analyze(EXAMPLE)
    assert analysis.ok
    assert analysis.issues == []
    topology = analysis.topology
    assert topology.name == "Multicast con dos LAN"
    assert list(topology.devices) == ["R1", "R2", "SW1", "PC1", "PC2"]
    assert [str(s.network) for s in topology.segments] == [
        "10.0.12.0/24", "192.168.1.0/24", "192.168.2.0/24",
    ]
    # El switch une a R1 f1/0 y a PC1 en un solo segmento.
    assert [(m.device, m.port) for m in topology.segments[1].members] == [
        ("R1", "f1/0"), ("PC1", "e0"),
    ]
    r1, r2 = topology.devices["R1"], topology.devices["R2"]
    assert r1.ospf and r1.multicast
    assert [(p.peer, str(p.address), p.source.name) for p in r1.msdp_peers] == [
        ("R2", "10.0.12.2", "f0/0"),
    ]
    assert [(p.peer, str(p.address)) for p in r2.msdp_peers] == [("R1", "10.0.12.1")]
    assert [str(g) for g in r2.interfaces["f0/0"].igmp_groups] == ["239.1.1.1"]
    assert str(topology.devices["PC1"].gateway) == "192.168.1.254"


def test_names_are_resolved_without_case() -> None:
    analysis = analyze("router R1\nrouter R2\nr1 -- r2\nip r1 f0/0 10.0.0.1/30\nip R2 F0/0 10.0.0.2/30")
    assert analysis.ok
    assert analysis.topology.links[0].a.device == "R1"


def test_omitted_ports_take_the_first_free_one() -> None:
    topology = analyze("router R1\nswitch SW1\npc PC1 PC2\nPC1 -- SW1\nPC2 -- SW1\nR1 -- SW1 e0").topology
    ends = [(link.a.port, link.b.port) for link in topology.links]
    # e0 lo pidió la línea 6, así que los enlaces sin puerto empiezan en e1.
    assert ends == [("e0", "e1"), ("e0", "e2"), ("f0/0", "e0")]


# --- Validación: equipos y enlaces ----------------------------------------

def test_empty_topology() -> None:
    assert _errors("# nada") == [(None, "La topología no tiene equipos. Declara uno, por ejemplo «router R1».")]


def test_duplicate_names_ignore_case() -> None:
    assert _has(_errors("router R1\npc r1"), 2, "«r1» ya se declaró en la línea 1")


def test_router_limit() -> None:
    text = "\n".join(f"router R{n}" for n in range(1, 9))
    errors = _errors(text)
    assert [line for line, _ in errors] == [7]
    assert "hasta 6 routers" in errors[0][1]
    assert analyze(text, max_routers=8).ok


def test_undeclared_device() -> None:
    assert _has(_errors("router R1\nR1 -- R3"), 2, "«R3» no está declarado")


def test_self_link() -> None:
    assert _has(_errors("router R1\nR1 f0/0 -- R1 f1/0"), 2, "consigo mismo")


def test_unknown_port_lists_the_real_ones() -> None:
    errors = _errors("router R1 R2\nR1 f3/0 -- R2")
    assert _has(errors, 2, "Sus puertos son: f0/0, f1/0, f1/1, f2/0, f2/1")


def test_port_used_twice() -> None:
    errors = _errors("router R1 R2 R3\nR1 f0/0 -- R2\nR1 f0/0 -- R3")
    assert _has(errors, 3, "El puerto f0/0 de «R1» ya está conectado (línea 2)")


def test_pc_has_a_single_port() -> None:
    errors = _errors("pc PC1 PC2 PC3\nPC1 -- PC2\nPC1 -- PC3")
    assert _has(errors, 3, "«PC1» ya no tiene puertos libres: e0")


def test_switch_loop_is_an_error() -> None:
    errors = _errors("switch SW1 SW2\nSW1 -- SW2\nSW2 -- SW1")
    assert _has(errors, 3, "cierra un ciclo entre switches o hubs")


def test_loop_through_three_switches() -> None:
    errors = _errors("switch A B C\nA -- B\nB -- C\nC -- A")
    assert [line for line, _ in errors] == [4]


def test_router_between_switches_is_not_a_loop() -> None:
    analysis = analyze("switch SW1 SW2\nrouter R1\nSW1 -- R1\nR1 -- SW2\nSW1 -- SW2")
    assert all("ciclo" not in issue.message for issue in analysis.issues)


def test_unlinked_device_warning() -> None:
    warnings = _messages("pc PC1 PC2 PC3\nPC1 -- PC2", Severity.WARNING)
    assert _has(warnings, 1, "«PC3» no está conectado a nada")


# --- Validación: direcciones ----------------------------------------------

def test_switch_has_no_ip() -> None:
    assert _has(_errors("switch SW1\nip SW1 10.0.0.1/24"), 2, "no llevan IP")


def test_router_ip_needs_a_port() -> None:
    assert _has(_errors("router R1\nip R1 10.0.0.1/24"), 2, "Indica el puerto de «R1»: «ip R1 f0/0 10.0.0.1/24»")


def test_pc_ip_without_port_uses_e0() -> None:
    assert analyze(TWO_PCS).ok


@pytest.mark.parametrize(
    ("address", "fragment"),
    [
        ("10.0.0.0/24", "es la dirección de red de 10.0.0.0/24; usa una entre 10.0.0.1 y 10.0.0.254"),
        ("10.0.0.255/24", "es la dirección de difusión"),
        ("10.0.0.1/31", "Usa un prefijo entre /1 y /30"),
        ("10.0.0.1/32", "no caben dos equipos"),
        ("239.1.1.1/24", "es una dirección multicast"),
        ("127.0.0.1/8", "está reservada"),
        ("0.0.0.1/24", "está reservada"),
    ],
)
def test_invalid_host_addresses(address: str, fragment: str) -> None:
    assert _has(_errors(f"pc PC1\nip PC1 {address}"), 2, fragment)


def test_duplicate_ip() -> None:
    errors = _errors("pc PC1 PC2\nPC1 -- PC2\nip PC1 10.0.0.1/24\nip PC2 10.0.0.1/24")
    assert _has(errors, 4, "La IP 10.0.0.1 ya es de PC1 e0 (línea 3)")


def test_interface_with_two_ips() -> None:
    errors = _errors("router R1\nip R1 f0/0 10.0.0.1/24\nip R1 f0/0 10.0.1.1/24")
    assert _has(errors, 3, "R1 f0/0 ya tiene la IP 10.0.0.1/24 (línea 2)")


def test_ip_on_unlinked_port_warns() -> None:
    warnings = _messages("router R1\nip R1 f0/0 10.0.0.1/24", Severity.WARNING)
    assert _has(warnings, 2, "tiene IP pero no está conectado")


def test_same_segment_different_network() -> None:
    errors = _errors("pc PC1 PC2\nPC1 -- PC2\nip PC1 10.0.0.1/24\nip PC2 10.0.1.2/24")
    assert _has(errors, 4, "comparte segmento con PC1 e0 (10.0.0.1/24) pero está en otra red. Usa una IP de 10.0.0.0/24")


def test_overlapping_router_interfaces() -> None:
    text = "router R1\nswitch SW1\nR1 f0/0 -- SW1\nR1 f1/0 -- SW1\nip R1 f0/0 10.0.0.1/24\nip R1 f1/0 10.0.0.2/24"
    assert _has(_errors(text), 6, "se encima con la red de f0/0")


def test_same_network_in_two_segments_warns() -> None:
    text = (
        "router R1\npc PC1 PC2\nR1 f0/0 -- PC1\nR1 f1/0 -- PC2\n"
        "ip PC1 10.0.0.1/24\nip PC2 10.0.0.2/24\nip R1 f0/0 10.0.0.254/24\nip R1 f1/0 10.1.0.254/24"
    )
    analysis = analyze(text)
    assert _has(_errors(text), 6, "comparte segmento") is False
    assert any("se usa en dos segmentos distintos" in i.message for i in analysis.issues)


def test_pc_without_ip_warns() -> None:
    warnings = _messages("pc PC1 PC2\nPC1 -- PC2\nip PC2 10.0.0.2/24", Severity.WARNING)
    assert _has(warnings, 1, "«PC1» no tiene IP")


def test_pc_without_ip_suggests_free_address_of_its_network() -> None:
    text = (
        "router R1\npc PC1 PC2\nswitch SW1\nR1 f0/0 -- SW1\nPC1 -- SW1\nPC2 -- SW1\n"
        "ip R1 f0/0 10.0.1.1/24\nip PC2 10.0.1.2/24"
    )
    warnings = _messages(text, Severity.WARNING)
    assert _has(warnings, 2, "agrégala con «ip PC1 10.0.1.3/24 gw 10.0.1.1».")


def test_segment_without_ip_gets_free_network_and_router_address() -> None:
    text = (
        "router R1\npc PC1 PC2\nR1 f0/0 -- PC1\nR1 f1/0 -- PC2\n"
        "ip R1 f1/0 192.168.1.1/24\nip PC2 192.168.1.2/24 gw 192.168.1.1"
    )
    warnings = _messages(text, Severity.WARNING)
    assert _has(
        warnings, 2,
        "«ip PC1 192.168.2.2/24 gw 192.168.2.1» (y al router, «ip R1 f0/0 192.168.2.1/24»)",
    )


def test_suggestions_do_not_repeat_addresses() -> None:
    warnings = _messages("pc PC1 PC2\nPC1 -- PC2", Severity.WARNING)
    assert _has(warnings, 1, "«ip PC1 192.168.1.1/24».")
    assert _has(warnings, 1, "«ip PC2 192.168.1.2/24».")


def test_suggested_address_is_valid() -> None:
    text = "router R1\npc PC1\nswitch SW1\nR1 f0/0 -- SW1\nPC1 -- SW1"
    fixed = text + "\nip R1 f0/0 192.168.1.1/24\nip PC1 192.168.1.2/24 gw 192.168.1.1"
    assert _has(_messages(text, Severity.WARNING), 2, "«ip PC1 192.168.1.2/24 gw 192.168.1.1»")
    assert not [m for m in _messages(fixed) if "no tiene IP" in m[1]]


def test_router_port_without_ip_is_info() -> None:
    infos = _messages("router R1\npc PC1\nR1 -- PC1\nip PC1 10.0.0.1/24", Severity.INFO)
    assert _has(infos, 3, "R1 f0/0 está conectado pero no tiene IP")


# --- Validación: puerta de enlace -----------------------------------------

def test_gateway_only_for_pcs() -> None:
    assert _has(_errors("router R1\nip R1 f0/0 10.0.0.1/24 gw 10.0.0.2"), 2, "Solo las PC llevan «gw»")


@pytest.mark.parametrize(
    ("gateway", "fragment"),
    [
        ("10.0.0.1", "no puede ser la IP de la misma PC"),
        ("10.0.1.1", "no es un equipo de la red 10.0.0.0/24 de PC1 e0"),
        ("10.0.0.0", "no es un equipo de la red"),
        ("10.0.0.255", "no es un equipo de la red"),
    ],
)
def test_bad_gateway(gateway: str, fragment: str) -> None:
    assert _has(_errors(f"pc PC1\nip PC1 10.0.0.1/24 gw {gateway}"), 2, fragment)


def test_gateway_must_be_a_router_of_the_segment() -> None:
    text = "router R1\npc PC1\nR1 -- PC1\nip R1 f0/0 10.0.0.254/24\nip PC1 10.0.0.1/24 gw 10.0.0.253"
    warnings = _messages(text, Severity.WARNING)
    assert _has(warnings, 5, "Ningún router del segmento de «PC1» tiene la IP 10.0.0.253")


# --- Validación: funciones de los routers ---------------------------------

def test_features_only_on_routers() -> None:
    assert _has(_errors("pc PC1\nPC1 ospf"), 2, "Solo los routers usan «ospf»; «PC1» es PC (VPCS)")


def test_repeated_feature_warns() -> None:
    text = "router R1\nip R1 f0/0 10.0.0.1/24\nR1 ospf\nR1 ospf"
    assert _has(_messages(text, Severity.WARNING), 4, "ya tiene «ospf» (línea 3)")


def test_feature_without_addresses_warns() -> None:
    assert _has(_messages("router R1\nR1 multicast", Severity.WARNING), 2, "no tendrá dónde funcionar")


ROUTERS = "router R1 R2\nR1 f0/0 -- R2 f0/0\nip R1 f0/0 10.0.12.1/24\nip R2 f0/0 10.0.12.2/24\n"


def test_static_route() -> None:
    analysis = analyze(ROUTERS + "ruta R1 192.168.2.0/24 via 10.0.12.2")
    route = analysis.topology.devices["R1"].routes[0]
    assert (str(route.network), str(route.next_hop)) == ("192.168.2.0/24", "10.0.12.2")
    assert analysis.ok


@pytest.mark.parametrize(
    ("route", "severity", "fragment"),
    [
        ("ruta R1 192.168.2.1/24 via 10.0.12.2", Severity.ERROR, "Escribe la red, no un equipo: «192.168.2.0/24»"),
        ("ruta R1 192.168.2.0/24 via 10.0.12.1", Severity.ERROR, "es de «R1» mismo"),
        ("ruta R1 192.168.2.0/24 via 10.0.13.2", Severity.ERROR, "no está en una red conectada a «R1» (las suyas: 10.0.12.0/24)"),
        ("ruta R1 10.0.12.0/24 via 10.0.12.2", Severity.WARNING, "la ruta sobra"),
        ("ruta R1 192.168.2.0/24 via 10.0.12.9", Severity.WARNING, "Ningún equipo tiene la IP 10.0.12.9"),
    ],
)
def test_route_problems(route: str, severity: Severity, fragment: str) -> None:
    assert _has(_messages(ROUTERS + route, severity), 5, fragment)


def test_igmp_join_defaults_to_first_addressed_interface() -> None:
    analysis = analyze(ROUTERS + "R2 multicast\nR2 igmp-join 239.1.1.1")
    assert [str(g) for g in analysis.topology.devices["R2"].interfaces["f0/0"].igmp_groups] == ["239.1.1.1"]
    assert analysis.issues == []


@pytest.mark.parametrize(
    ("join", "severity", "fragment"),
    [
        ("R2 igmp-join 10.0.0.1", Severity.ERROR, "no es un grupo multicast"),
        ("R2 igmp-join 224.0.0.5", Severity.ERROR, "224.0.0.x están reservados"),
        ("R2 igmp-join 239.1.1.1 f1/0", Severity.ERROR, "R2 f1/0 no tiene IP"),
        ("R2 igmp-join 239.1.1.1 f9/9", Severity.ERROR, "no tiene el puerto «f9/9»"),
        ("R2 igmp-join 239.1.1.1", Severity.WARNING, "Agrega «R2 multicast»"),
    ],
)
def test_igmp_join_problems(join: str, severity: Severity, fragment: str) -> None:
    assert _has(_messages(ROUTERS + join, severity), 5, fragment)


def test_igmp_join_needs_an_address() -> None:
    assert _has(_errors("router R1\nR1 igmp-join 239.1.1.1"), 2, "no tiene interfaces con IP")


@pytest.mark.parametrize(
    ("lines", "severity", "fragment"),
    [
        ("R1 msdp R2", Severity.ERROR, "agrega «R1 multicast» y «R2 multicast»"),
        ("R1 multicast\nR2 multicast\nR1 msdp R1", Severity.ERROR, "par MSDP de sí mismo"),
        ("R1 multicast\nR2 multicast\nR1 msdp R2\nR2 msdp R1", Severity.WARNING, "ya son pares MSDP"),
        ("R1 multicast\nR1 msdp PC9", Severity.ERROR, "«PC9» no está declarado"),
    ],
)
def test_msdp_problems(lines: str, severity: Severity, fragment: str) -> None:
    assert any(fragment in message for _, message in _messages(ROUTERS + lines, severity))


def test_msdp_needs_a_shared_network() -> None:
    text = (
        "router R1 R2 R3\nR1 f0/0 -- R2 f0/0\nR2 f1/0 -- R3 f0/0\n"
        "ip R1 f0/0 10.0.12.1/24\nip R2 f0/0 10.0.12.2/24\n"
        "ip R2 f1/0 10.0.23.2/24\nip R3 f0/0 10.0.23.3/24\n"
        "R1 multicast\nR3 multicast\nR1 msdp R3"
    )
    assert _has(_errors(text), 10, "no comparten una red")


# --- Validación: alcance --------------------------------------------------

THREE_NETS = (
    "router R1 R2\npc PC1 PC2\nR1 f0/0 -- R2 f0/0\nR1 f1/0 -- PC1\nR2 f1/0 -- PC2\n"
    "ip R1 f0/0 10.0.12.1/24\nip R2 f0/0 10.0.12.2/24\n"
    "ip R1 f1/0 192.168.1.254/24\nip R2 f1/0 192.168.2.254/24\n"
    "ip PC1 192.168.1.1/24 gw 192.168.1.254\nip PC2 192.168.2.1/24 gw 192.168.2.254\n"
)


def test_routers_without_routes_warn() -> None:
    warnings = _messages(THREE_NETS, Severity.WARNING)
    assert _has(warnings, 1, "«R1» no tiene ruta hacia 192.168.2.0/24")
    assert _has(warnings, 1, "«R2» no tiene ruta hacia 192.168.1.0/24")


def test_ospf_on_both_routers_reaches_everything() -> None:
    assert analyze(THREE_NETS + "R1 ospf\nR2 ospf").issues == []


def test_ospf_on_one_router_is_not_enough() -> None:
    warnings = _messages(THREE_NETS + "R1 ospf", Severity.WARNING)
    assert len([m for _, m in warnings if "no tiene ruta" in m]) == 2


def test_static_routes_cover_remote_networks() -> None:
    text = THREE_NETS + "ruta R1 192.168.0.0/16 via 10.0.12.2\nruta R2 192.168.1.0/24 via 10.0.12.1"
    assert analyze(text).issues == []


def test_ospf_across_three_routers() -> None:
    text = (
        "router R1 R2 R3\nR1 -- R2\nR2 f1/0 -- R3\n"
        "ip R1 f0/0 10.0.12.1/24\nip R2 f0/0 10.0.12.2/24\n"
        "ip R2 f1/0 10.0.23.2/24\nip R3 f0/0 10.0.23.3/24\n"
        "R1 ospf\nR2 ospf\nR3 ospf"
    )
    assert analyze(text).issues == []


def test_pc_without_gateway_is_info() -> None:
    text = THREE_NETS.replace(" gw 192.168.1.254", "") + "R1 ospf\nR2 ospf"
    infos = _messages(text, Severity.INFO)
    assert _has(infos, 2, "«PC1» no tiene «gw»: solo llega a equipos de 192.168.1.0/24")


def test_single_network_has_no_reachability_notes() -> None:
    assert analyze(TWO_PCS).issues == []


# --- Configuraciones ------------------------------------------------------

def test_router_config_matches_the_capture_guide() -> None:
    topology = analyze(EXAMPLE).topology
    assert topology.devices["R2"].config == """\
! Configuración generada por ESCOMPack
hostname R2
!
no ip domain-lookup
ip multicast-routing
!
interface FastEthernet0/0
 ip address 10.0.12.2 255.255.255.0
 ip pim sparse-dense-mode
 ip pim query-interval 1
 ip igmp query-interval 10
 ip igmp query-max-response-time 5
 ip igmp join-group 239.1.1.1
 no shutdown
!
interface FastEthernet1/0
 ip address 192.168.2.254 255.255.255.0
 ip pim sparse-dense-mode
 ip pim query-interval 1
 ip igmp query-interval 10
 ip igmp query-max-response-time 5
 no shutdown
!
router ospf 1
 network 10.0.12.0 0.0.0.255 area 0
 network 192.168.2.0 0.0.0.255 area 0
!
ip msdp peer 10.0.12.1 connect-source FastEthernet0/0
!
line con 0
 privilege level 15
 logging synchronous
!
end
"""


def test_plain_router_config() -> None:
    topology = analyze(ROUTERS + "ruta R1 192.168.2.0/24 via 10.0.12.2").topology
    config = router_config(topology.devices["R1"])
    assert "ip multicast-routing" not in config
    assert "ip pim" not in config
    assert "router ospf" not in config
    assert "ip route 192.168.2.0 255.255.255.0 10.0.12.2\n" in config
    # Solo f0/0 está conectado: las demás interfaces quedan apagadas.
    assert config.count("interface ") == 1


def test_linked_port_without_ip_is_turned_on() -> None:
    topology = analyze("router R1\npc PC1\nR1 -- PC1").topology
    assert "interface FastEthernet0/0\n no shutdown\n" in router_config(topology.devices["R1"])


def test_pc_scripts() -> None:
    topology = analyze(EXAMPLE).topology
    assert topology.devices["PC1"].config == "set pcname PC1\nip 192.168.1.1/24 192.168.1.254\n"
    without_gateway = analyze(TWO_PCS).topology.devices["PC2"]
    assert pc_script(without_gateway) == "set pcname PC2\nip 192.168.1.2/24\n"


def test_switch_has_no_config_and_errors_generate_none() -> None:
    assert analyze(EXAMPLE).topology.devices["SW1"].config is None
    broken = analyze(EXAMPLE + "\nruter R9")
    assert not broken.ok
    assert all(device.config is None for device in broken.topology.devices.values())


# --- Disposición ----------------------------------------------------------

def test_layout_is_deterministic_and_centered() -> None:
    first = [(d.x, d.y) for d in analyze(EXAMPLE).topology.devices.values()]
    second = [(d.x, d.y) for d in analyze(EXAMPLE).topology.devices.values()]
    assert first == second
    assert abs(sum(x for x, _ in first)) <= len(first)
    assert abs(sum(y for _, y in first)) <= len(first)


def test_layout_separates_devices_and_keeps_links_short() -> None:
    topology = analyze(EXAMPLE).topology
    points = {name: (d.x, d.y) for name, d in topology.devices.items()}
    distances = [
        ((points[a][0] - points[b][0]) ** 2 + (points[a][1] - points[b][1]) ** 2) ** 0.5
        for a in points for b in points if a < b
    ]
    assert min(distances) > EDGE_LENGTH * 0.6
    for link in topology.links:
        (ax, ay), (bx, by) = points[link.a.device], points[link.b.device]
        assert ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 < EDGE_LENGTH * 2


def test_layout_of_one_device() -> None:
    device = analyze("router R1").topology.devices["R1"]
    assert (device.x, device.y) == (0, 0)


# --- API ------------------------------------------------------------------

async def _call(method: str, url: str, settings: AppSettings | None = None, **kwargs: Any) -> httpx.Response:
    app = FastAPI()
    app.include_router(router_topology_builder)
    if settings is not None:
        app.dependency_overrides[get_app_settings] = lambda: settings
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, url, **kwargs)


@pytest.mark.anyio
async def test_parse_endpoint() -> None:
    response = await _call("POST", "/api/topology-builder/parse", json={"text": EXAMPLE})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["name"] == "Multicast con dos LAN"
    assert body["issues"] == []
    r2 = body["devices"][1]
    assert (r2["name"], r2["kind"], r2["template"], r2["line"]) == ("R2", "router", "c7200", 4)
    assert r2["interfaces"][0] == {
        "port": "f0/0",
        "long_name": "FastEthernet0/0",
        "linked": True,
        "address": "10.0.12.2/24",
        "igmp_groups": ["239.1.1.1"],
    }
    assert r2["config"].startswith("! Configuración generada por ESCOMPack\nhostname R2")
    assert body["devices"][3]["gateway"] == "192.168.1.254"
    assert body["links"][0] == {
        "a": {"device": "R1", "port": "f0/0"},
        "b": {"device": "R2", "port": "f0/0"},
        "line": 10,
    }
    assert body["segments"][1]["network"] == "192.168.1.0/24"


@pytest.mark.anyio
async def test_parse_endpoint_with_errors() -> None:
    response = await _call("POST", "/api/topology-builder/parse", json={"text": "ruter R1"})
    body = response.json()
    assert response.status_code == 200
    assert body["ok"] is False
    assert body["issues"] == [
        {"severity": "error", "message": "No entiendo «ruter». ¿Quisiste decir «router»?", "line": 1}
    ]


@pytest.mark.anyio
async def test_parse_endpoint_rejects_huge_text() -> None:
    response = await _call("POST", "/api/topology-builder/parse", json={"text": "#" * 20_001})
    assert response.status_code == 422


@pytest.mark.anyio
async def test_router_limit_comes_from_settings() -> None:
    text = "router R1 R2 R3"
    response = await _call(
        "POST", "/api/topology-builder/parse", AppSettings(topology_max_routers=2), json={"text": text}
    )
    assert "hasta 2 routers" in response.json()["issues"][0]["message"]


@pytest.mark.anyio
async def test_catalog_endpoint() -> None:
    response = await _call("GET", "/api/topology-builder/catalog", AppSettings(topology_max_routers=4))
    body = response.json()
    assert body["max_routers"] == 4
    assert [d["kind"] for d in body["devices"]] == ["router", "switch", "hub", "pc"]
    assert body["devices"][0]["ports"] == ["f0/0", "f1/0", "f1/1", "f2/0", "f2/1"]
    assert body["devices"][3] == {"kind": "pc", "label": "PC (VPCS)", "template": "VPCS", "ports": ["e0"]}


# --- Equipos acomodados a mano --------------------------------------------

def test_fixed_devices_stay_put_and_the_rest_moves_around_them() -> None:
    fixed = {"R1": (500, -300), "SW1": (650, -300)}
    topology = analyze(EXAMPLE, positions=fixed).topology
    assert (topology.devices["R1"].x, topology.devices["R1"].y) == (500, -300)
    assert (topology.devices["SW1"].x, topology.devices["SW1"].y) == (650, -300)
    free = [d for name, d in topology.devices.items() if name not in fixed]
    assert free
    for device in free:
        # Alrededor de los fijos (la gravedad va hacia su centro), no en el origen.
        assert ((device.x - 575) ** 2 + (device.y + 300) ** 2) ** 0.5 < EDGE_LENGTH * 4
    for link in topology.links:
        a, b = topology.devices[link.a.device], topology.devices[link.b.device]
        assert ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 < EDGE_LENGTH * 2


def test_all_fixed_keeps_every_position() -> None:
    names = list(analyze(EXAMPLE).topology.devices)
    fixed = {name: (index * 10, -index * 10) for index, name in enumerate(names)}
    topology = analyze(EXAMPLE, positions=fixed).topology
    assert {name: (d.x, d.y) for name, d in topology.devices.items()} == fixed


def test_unknown_fixed_names_are_ignored() -> None:
    plain = [(d.x, d.y) for d in analyze(EXAMPLE).topology.devices.values()]
    ghost = [(d.x, d.y) for d in analyze(EXAMPLE, positions={"NOEXISTE": (1, 2)}).topology.devices.values()]
    assert ghost == plain


def test_single_fixed_device() -> None:
    device = analyze("router R1", positions={"R1": (40, 70)}).topology.devices["R1"]
    assert (device.x, device.y) == (40, 70)


@pytest.mark.anyio
async def test_parse_accepts_positions() -> None:
    response = await _call(
        "POST", "/api/topology-builder/parse",
        json={"text": "router R1\nrouter R2\nR1 f0/0 -- R2 f0/0", "positions": {"R1": {"x": 300, "y": 200}}},
    )
    assert response.status_code == 200
    devices = {d["name"]: d for d in response.json()["devices"]}
    assert (devices["R1"]["x"], devices["R1"]["y"]) == (300, 200)


@pytest.mark.anyio
async def test_parse_rejects_coordinates_out_of_range() -> None:
    response = await _call(
        "POST", "/api/topology-builder/parse",
        json={"text": "router R1", "positions": {"R1": {"x": 10**6, "y": 0}}},
    )
    assert response.status_code == 422
