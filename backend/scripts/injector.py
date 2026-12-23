#!/usr/bin/env python3
"""Inyector de tramas de ESCOMPack: puente entre el backend y GNS3.

Se ejecuta en WSL, **fuera de Docker**, con ``make inyector`` (o
``python3 backend/scripts/injector.py``). Solo usa la biblioteca estándar.

Por qué existe
--------------
El reenvío mete tramas Ethernet en la topología por el *túnel UDP* de un
nodo Cloud de GNS3: cada datagrama que llega al puerto local del túnel
(``lport``) es una trama que uBridge entrega al enlace. Pero uBridge hace
``connect()`` sobre su socket UDP, así que **solo acepta datagramas que
vengan exactamente de** ``rhost:rport``. El backend corre en Docker
Desktop, que reescribe el puerto de origen al reenviar hacia Windows, y sus
datagramas se descartan. Desde WSL (modo de red *mirrored*) el puerto de
origen se conserva: este programa recibe las tramas del backend por TCP y
las manda por UDP desde el puerto fijo que espera el Cloud.

Protocolo (TCP, solo en 127.0.0.1)
---------------------------------
Mensajes con *length-prefixed framing*: 4 bytes con la longitud (entero sin
signo, *big-endian*) seguidos de esa cantidad de bytes.

1. El cliente manda un mensaje JSON con ``action``:

   - ``{"action": "ping"}`` → responde ``{"ok": true, "version": 1}`` y
     cierra.
   - ``{"action": "send", "target_host": "127.0.0.1", "target_port":
     20500, "source_port": 31500}`` → abre un socket UDP en
     ``source_port`` y responde ``{"ok": true}``, o ``{"ok": false,
     "error": "..."}`` si no pudo (p. ej. el puerto está ocupado).

2. Tras un ``send`` aceptado, cada mensaje es una trama que se manda tal
   cual como un datagrama. Un mensaje vacío termina: responde ``{"ok":
   true, "sent": <tramas enviadas>}``.
"""

import argparse
import asyncio
import json
import logging
import socket
import struct

PROTOCOL_VERSION = 1
DEFAULT_PORT = 8765
# Longitud de un mensaje: entero de 32 bits sin signo, big-endian.
LENGTH = struct.Struct("!I")
# Una trama nunca pasa de 65 535 bytes (máximo de un datagrama UDP).
MAX_MESSAGE = 65_535

logger = logging.getLogger("injector")


class ProtocolError(Exception):
    """El cliente mandó algo que no sigue el protocolo."""


def encode_message(payload: bytes) -> bytes:
    """Antepone la longitud a ``payload`` (*length-prefixed framing*).

    :param payload: Contenido del mensaje.
    :returns: Longitud de 4 bytes seguida del contenido.
    :raises ProtocolError: Si el contenido pasa de :data:`MAX_MESSAGE`.
    """
    if len(payload) > MAX_MESSAGE:
        raise ProtocolError(f"El mensaje mide {len(payload)} bytes; el máximo es {MAX_MESSAGE}.")
    return LENGTH.pack(len(payload)) + payload


async def read_message(reader: asyncio.StreamReader) -> bytes:
    """Lee un mensaje completo.

    :raises asyncio.IncompleteReadError: Si la conexión se cierra a la mitad.
    :raises ProtocolError: Si la longitud anunciada pasa del máximo.
    """
    (length,) = LENGTH.unpack(await reader.readexactly(LENGTH.size))
    if length > MAX_MESSAGE:
        raise ProtocolError(f"Mensaje de {length} bytes; el máximo es {MAX_MESSAGE}.")
    return await reader.readexactly(length)


def _reply(writer: asyncio.StreamWriter, body: dict[str, object]) -> None:
    writer.write(encode_message(json.dumps(body).encode()))


def _port(value: object, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 65_535:
        raise ProtocolError(f"«{name}» debe ser un puerto entre 1 y 65535.")
    return value


def open_udp(source_port: int, target_host: str, target_port: int) -> socket.socket:
    """Socket UDP con origen en ``source_port`` y destino fijo.

    Sin ``SO_REUSEADDR``: si otro programa (u otro envío) ya usa el puerto,
    falla en lugar de repartir las tramas entre dos remitentes.

    :raises OSError: Si no se puede usar el puerto o resolver el destino.
    """
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        udp.bind(("", source_port))
        udp.connect((target_host, target_port))
    except OSError:
        udp.close()
        raise
    return udp


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Atiende una conexión del backend según el protocolo del módulo."""
    peer = writer.get_extra_info("peername")
    try:
        try:
            request = json.loads(await read_message(reader))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ProtocolError("La petición no es JSON válido.") from error
        if not isinstance(request, dict):
            raise ProtocolError("La petición debe ser un objeto JSON.")

        match request.get("action"):
            case "ping":
                _reply(writer, {"ok": True, "version": PROTOCOL_VERSION})
            case "send":
                await _send_frames(request, reader, writer)
            case other:
                raise ProtocolError(f"Acción desconocida: {other!r}.")
    except ProtocolError as error:
        logger.warning("%s: %s", peer, error)
        _reply(writer, {"ok": False, "error": str(error)})
    except (asyncio.IncompleteReadError, ConnectionError):
        logger.info("%s cortó el envío (cancelado o interrumpido)", peer)
    finally:
        try:
            await writer.drain()
        except ConnectionError:
            pass
        writer.close()


async def _send_frames(
    request: dict[str, object], reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> None:
    host = request.get("target_host")
    if not isinstance(host, str) or not host:
        raise ProtocolError("Falta «target_host».")
    target_port = _port(request.get("target_port"), "target_port")
    source_port = _port(request.get("source_port"), "source_port")
    try:
        udp = open_udp(source_port, host, target_port)
    except OSError as error:
        raise ProtocolError(
            f"No se pudo mandar desde el puerto UDP {source_port}: {error.strerror or error}."
        ) from error

    with udp:
        _reply(writer, {"ok": True})
        await writer.drain()
        sent = 0
        while frame := await read_message(reader):
            try:
                udp.send(frame)
            except OSError as error:
                raise ProtocolError(f"No se pudo mandar la trama {sent + 1}: {error}.") from error
            sent += 1
        logger.info("%s: %d tramas de :%d a %s:%d", writer.get_extra_info("peername"),
                    sent, source_port, host, target_port)
        _reply(writer, {"ok": True, "sent": sent})


async def serve(host: str, port: int) -> None:
    """Escucha conexiones del backend hasta que se interrumpa."""
    server = await asyncio.start_server(handle_client, host, port)
    logger.info("Inyector escuchando en %s:%d (Ctrl+C para salir)", host, port)
    async with server:
        await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1",
                        help="dirección donde escucha (por omisión solo esta máquina)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="puerto TCP")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        asyncio.run(serve(args.host, args.port))
    except KeyboardInterrupt:
        logger.info("Inyector detenido")


if __name__ == "__main__":
    main()
