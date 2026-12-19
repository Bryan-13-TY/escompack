"""Vuelca el contenido de los paquetes DVMRP, PIM y MSDP de uno o más PCAP.

Sirve para ver, byte por byte, cómo viaja cada mensaje y así definir cómo
parsearlo. No modifica nada ni necesita la base de datos.

Uso, desde ``backend/``::

    python3 scripts/dump_multicast.py captures/Capture_dvmrp_*.pcap
    python3 scripts/dump_multicast.py captures/*.pcap --output volcado.txt

Por cada paquete imprime: resumen, encabezado IP, cuerpo del protocolo en
hexadecimal (con offsets) y lo que se puede leer de él (tipo, código,
checksum y, en PIM Hello y MSDP, las opciones y los TLV).
"""

import argparse
import struct
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

from scapy.layers.inet import IP, TCP
from scapy.layers.l2 import Ether
from scapy.packet import Packet
from scapy.utils import rdpcap

IP_PROTO_IGMP = 2
IP_PROTO_PIM = 103
IGMP_TYPE_DVMRP = 0x13
MSDP_PORT = 639

DVMRP_CODES = {
    1: "Probe", 2: "Report", 3: "Ask Neighbors", 4: "Neighbors",
    5: "Ask Neighbors 2", 6: "Neighbors 2", 7: "Prune", 8: "Graft",
    9: "Graft Ack",
}
PIM_TYPES = {
    0: "Hello", 1: "Register", 2: "Register-Stop", 3: "Join/Prune",
    4: "Bootstrap", 5: "Assert", 6: "Graft", 7: "Graft-Ack",
    8: "Candidate-RP-Advertisement",
}
PIM_HELLO_OPTIONS = {
    1: "Holdtime", 2: "LAN Prune Delay", 19: "DR Priority",
    20: "Generation ID", 21: "State Refresh Capable", 24: "Address List",
}
MSDP_TYPES = {
    1: "Source-Active", 2: "Source-Active Request",
    3: "Source-Active Response", 4: "Keepalive", 5: "Notification",
    6: "Traceroute in Progress", 7: "Traceroute Reply",
}


def internet_checksum_ok(data: bytes) -> bool:
    """Indica si el checksum de Internet (RFC 1071) del bloque es válido.

    Suma en complemento a uno de palabras de 16 bits; el resultado es
    ``0xFFFF`` cuando el checksum incluido en ``data`` es correcto.

    :param data: Mensaje completo, con su campo de checksum.
    :returns: ``True`` si el checksum es válido.
    """
    if len(data) % 2:
        data += b"\x00"
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return total == 0xFFFF


def hexdump(data: bytes, indent: str = "    ") -> str:
    """Formatea bytes como líneas ``offset  hex  ascii`` de 16 bytes."""
    lines = []
    for start in range(0, len(data), 16):
        chunk = data[start:start + 16]
        hex_part = " ".join(f"{byte:02x}" for byte in chunk)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{indent}{start:04x}  {hex_part:<47}  {text}")
    return "\n".join(lines) if lines else f"{indent}(vacío)"


def ip_body(packet: Packet) -> bytes:
    """Mensaje que lleva IP, sin el relleno de la trama Ethernet.

    Ethernet rellena las tramas hasta 60 bytes y Scapy deja ese relleno
    dentro de ``ip.payload``. Además, algunas versiones de Scapy
    reconstruyen la capa IGMP al pedir sus bytes. Por eso se leen los
    bytes originales de la trama y se corta con la "longitud total" de IP.

    :param packet: Trama Ethernet (sin VLAN) leída de un PCAP.
    :returns: Bytes entre el final del encabezado IP y el final del datagrama.
    """
    raw = getattr(packet, "original", None) or bytes(packet)
    header_length = (raw[14] & 0x0F) * 4
    total_length = struct.unpack("!H", raw[16:18])[0]
    return raw[14 + header_length:14 + total_length]


def tcp_data(packet: Packet) -> bytes:
    """Datos de aplicación de un segmento TCP, sin relleno de Ethernet."""
    segment = ip_body(packet)
    return segment[(segment[12] >> 4) * 4:]


def classify(packet: Packet) -> str | None:
    """Devuelve ``dvmrp``, ``pim`` o ``msdp``; ``None`` si no es ninguno."""
    if not packet.haslayer(IP):
        return None
    ip = packet[IP]
    payload = ip_body(packet)
    if ip.proto == IP_PROTO_IGMP and payload[:1] == bytes([IGMP_TYPE_DVMRP]):
        return "dvmrp"
    if ip.proto == IP_PROTO_PIM:
        return "pim"
    if packet.haslayer(TCP) and MSDP_PORT in (packet[TCP].sport, packet[TCP].dport):
        return "msdp"
    return None


def _describe_dvmrp(body: bytes) -> Iterator[str]:
    if len(body) < 8:
        yield "  Mensaje demasiado corto para un encabezado IGMP."
        return
    msg_type, code, _checksum = struct.unpack("!BBH", body[:4])
    yield f"  tipo=0x{msg_type:02x}  código={code} ({DVMRP_CODES.get(code, 'desconocido')})"
    yield f"  checksum válido: {internet_checksum_ok(body)}"
    reserved, capabilities, minor, major = struct.unpack("!BBBB", body[4:8])
    yield (
        f"  [hipótesis] reservado={reserved}  capacidades=0x{capabilities:02x}  "
        f"versión menor={minor}  versión mayor={major}"
    )
    yield f"  cuerpo tras el encabezado de 8 bytes: {len(body) - 8} bytes"
    if code == 6:
        yield from _describe_dvmrp_neighbors2(body[8:])


def _describe_dvmrp_neighbors2(blocks: bytes) -> Iterator[str]:
    """Bloques por interfaz de un mensaje Neighbors 2 (hipótesis a validar)."""
    offset = 0
    while offset + 8 <= len(blocks):
        local = ".".join(str(b) for b in blocks[offset:offset + 4])
        metric, threshold, flags, count = blocks[offset + 4:offset + 8]
        end = offset + 8 + 4 * count
        neighbors = [
            ".".join(str(b) for b in blocks[i:i + 4])
            for i in range(offset + 8, end, 4)
        ]
        yield (
            f"  interfaz {local}  métrica={metric}  umbral={threshold}  "
            f"banderas=0x{flags:02x}  vecinos={count}: {', '.join(neighbors)}"
        )
        if end > len(blocks):
            yield "    ATENCIÓN: la lista de vecinos excede el mensaje"
            return
        offset = end
    if offset != len(blocks):
        yield f"  sobran {len(blocks) - offset} bytes tras los bloques"


def _describe_pim(body: bytes) -> Iterator[str]:
    if len(body) < 4:
        yield "  Mensaje demasiado corto para un encabezado PIM."
        return
    first, _reserved, _checksum = struct.unpack("!BBH", body[:4])
    version, msg_type = first >> 4, first & 0x0F
    yield f"  versión={version}  tipo={msg_type} ({PIM_TYPES.get(msg_type, 'desconocido')})"
    # En Register el checksum solo cubre los primeros 8 bytes (RFC 7761).
    covered = body[:8] if msg_type == 1 else body
    yield f"  checksum válido: {internet_checksum_ok(covered)}"
    if msg_type == 0:
        yield from _describe_pim_hello(body[4:])


def _describe_pim_hello(options: bytes) -> Iterator[str]:
    offset = 0
    while offset + 4 <= len(options):
        option_type, length = struct.unpack("!HH", options[offset:offset + 4])
        value = options[offset + 4:offset + 4 + length]
        name = PIM_HELLO_OPTIONS.get(option_type, "desconocida")
        yield f"  opción {option_type} ({name}), longitud {length}: {value.hex(' ')}"
        offset += 4 + length
    if offset != len(options):
        yield f"  sobran {len(options) - offset} bytes tras las opciones"


def _describe_msdp(packet: Packet) -> Iterator[str]:
    tcp = packet[TCP]
    yield (
        f"  TCP {tcp.sport} -> {tcp.dport}  flags={tcp.sprintf('%TCP.flags%')}"
        f"  seq={tcp.seq}  ack={tcp.ack}"
    )
    data = tcp_data(packet)
    if not data:
        yield "  (sin datos de aplicación: control de TCP)"
        return
    offset = 0
    while offset + 3 <= len(data):
        msg_type, length = struct.unpack("!BH", data[offset:offset + 3])
        value = data[offset + 3:offset + length]
        name = MSDP_TYPES.get(msg_type, "desconocido")
        yield f"  TLV tipo={msg_type} ({name})  longitud={length}"
        yield f"    valor ({len(value)} bytes): {value.hex(' ')}"
        if length < 3 or offset + length > len(data):
            yield "    ATENCIÓN: el TLV no cabe en este segmento TCP (¿viene fragmentado?)"
            break
        offset += length
    if offset < len(data) and offset + 3 > len(data):
        yield f"  sobran {len(data) - offset} bytes al final"


def dump_packet(number: int, packet: Packet, kind: str, out: TextIO) -> None:
    """Escribe el volcado de un paquete."""
    ip = packet[IP]
    print(f"\n=== Paquete {number}  [{kind.upper()}] ===", file=out)
    print(f"  {packet.summary()}", file=out)
    print(
        f"  Ethernet {packet[Ether].src} -> {packet[Ether].dst}  "
        f"IP {ip.src} -> {ip.dst}  ttl={ip.ttl}  proto={ip.proto}  "
        f"opciones IP: {bytes(ip.options).hex() or 'ninguna'}",
        file=out,
    )
    body = ip_body(packet) if kind != "msdp" else tcp_data(packet)
    label = "Datos TCP" if kind == "msdp" else "Cuerpo IP (mensaje completo)"
    print(f"  {label}, {len(body)} bytes:", file=out)
    print(hexdump(body), file=out)
    describe = {
        "dvmrp": lambda: _describe_dvmrp(body),
        "pim": lambda: _describe_pim(body),
        "msdp": lambda: _describe_msdp(packet),
    }[kind]
    for line in describe():
        print(line, file=out)


def dump_file(path: Path, only: str | None, out: TextIO) -> int:
    """Vuelca los paquetes de un PCAP; devuelve cuántos reconoció."""
    print(f"\n##### {path} #####", file=out)
    recognized = 0
    for number, packet in enumerate(rdpcap(str(path)), start=1):
        kind = classify(packet)
        if kind is None or (only and kind != only):
            continue
        dump_packet(number, packet, kind, out)
        recognized += 1
    print(f"\n{recognized} paquetes reconocidos en {path.name}.", file=out)
    return recognized


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pcaps", nargs="+", type=Path, help="archivos PCAP")
    parser.add_argument("--only", choices=("dvmrp", "pim", "msdp"),
                        help="mostrar solo un protocolo")
    parser.add_argument("--output", type=Path, help="guardar el volcado en un archivo")
    args = parser.parse_args()

    out = args.output.open("w", encoding="utf-8") if args.output else sys.stdout
    try:
        for path in args.pcaps:
            dump_file(path, args.only, out)
    finally:
        if args.output:
            out.close()
            print(f"Volcado guardado en {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
