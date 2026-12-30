"""Configuraciones iniciales que se cargan en los equipos al crearlos.

- **Router c7200:** una *startup-config* de IOS 12.4 con el nombre, las IP de
  sus interfaces, OSPF, rutas estáticas y multicast (PIM, IGMP y MSDP). Los
  temporizadores de PIM e IGMP son los rápidos de la guía de captura
  (``docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md``), para que el tráfico
  aparezca pronto al capturar.
- **VPCS:** su script de inicio (``startup.vpc``) con el nombre y la IP.
- Switches y hubs no llevan configuración.

Solo se generan si la topología no tiene errores.
"""

from .catalog import DeviceKind
from .model import Device, Topology

#: Proceso OSPF (todas las interfaces con IP van al área 0).
OSPF_PROCESS = 1
OSPF_AREA = 0
#: Segundos entre *hello* de PIM.
PIM_QUERY_INTERVAL = 1
#: Segundos entre preguntas generales de IGMP, y tiempo máximo de respuesta.
IGMP_QUERY_INTERVAL = 10
IGMP_MAX_RESPONSE = 5
HEADER = "! Configuración generada por ESCOMPack"


def generate(topology: Topology) -> None:
    """Llena :attr:`~.model.Device.config` en routers y PC."""
    for device in topology.devices.values():
        match device.kind:
            case DeviceKind.ROUTER:
                device.config = router_config(device)
            case DeviceKind.PC:
                device.config = pc_script(device)
            case _:
                device.config = None


def router_config(device: Device) -> str:
    """*startup-config* de IOS para un router.

    Cada interfaz conectada o con IP se enciende (``no shutdown``); las
    demás quedan apagadas, como vienen en el c7200. Las máscaras van en
    notación decimal y las de OSPF como *wildcard* (la máscara invertida).
    """
    lines = [HEADER, f"hostname {device.name}", "!", "no ip domain-lookup"]
    if device.multicast:
        lines.append("ip multicast-routing")
    lines.append("!")

    for iface in device.interfaces.values():
        if iface.link is None and iface.address is None:
            continue
        lines.append(f"interface {iface.spec.long_name}")
        if iface.address is not None:
            lines.append(f" ip address {iface.address.ip} {iface.address.netmask}")
            if device.multicast:
                lines += [
                    " ip pim sparse-dense-mode",
                    f" ip pim query-interval {PIM_QUERY_INTERVAL}",
                    f" ip igmp query-interval {IGMP_QUERY_INTERVAL}",
                    f" ip igmp query-max-response-time {IGMP_MAX_RESPONSE}",
                ]
            lines += [f" ip igmp join-group {group}" for group in iface.igmp_groups]
        lines += [" no shutdown", "!"]

    if device.ospf:
        lines.append(f"router ospf {OSPF_PROCESS}")
        networks = dict.fromkeys(
            iface.address.network for iface in device.addressed() if iface.address
        )
        lines += [
            f" network {network.network_address} {network.hostmask} area {OSPF_AREA}"
            for network in networks
        ]
        lines.append("!")

    tail = [
        f"ip route {route.network.network_address} {route.network.netmask} {route.next_hop}"
        for route in device.routes
    ]
    tail += [
        f"ip msdp peer {peer.address} connect-source {peer.source.long_name}"
        for peer in device.msdp_peers
    ]
    if tail:
        lines += [*tail, "!"]

    # `privilege level 15`: la consola entra directo en modo privilegiado
    # (R1#), donde funcionan `clear ip msdp peer` y `configure terminal`.
    lines += ["line con 0", " privilege level 15", " logging synchronous", "!", "end"]
    return "\n".join(lines) + "\n"


def pc_script(device: Device) -> str:
    """Script de inicio de una VPCS: ``ip DIRECCION/PREFIJO [PUERTA]``."""
    lines = [f"set pcname {device.name}"]
    for iface in device.addressed():
        assert iface.address is not None
        gateway = f" {device.gateway}" if device.gateway is not None else ""
        lines.append(f"ip {iface.address.ip}/{iface.address.network.prefixlen}{gateway}")
    return "\n".join(lines) + "\n"
