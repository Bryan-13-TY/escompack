"""Cliente del inyector de tramas (``scripts/injector.py``).

El inyector corre en WSL, fuera de Docker, y manda por UDP las tramas que
recibe por TCP, desde el puerto fijo que espera el túnel del nodo Cloud de
GNS3 (ver el módulo del inyector). Este cliente habla su protocolo:
mensajes con *length-prefixed framing* (4 bytes de longitud, big-endian, y
el contenido), un JSON de petición y luego una trama por mensaje.
"""

import asyncio
import json
import struct
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

LENGTH = struct.Struct("!I")
MAX_MESSAGE = 65_535
PROTOCOL_VERSION = 1

#: Cómo se arranca el inyector: con el paquete de instalación local
#: (``Inyector.bat``) o desde el repositorio (``make inyector`` en WSL).
START_HINT = "con «Inyector.bat» (paquete de instalación) o con «make inyector» en WSL"


class InjectorError(Exception):
    """El inyector no está disponible o rechazó el envío; ``str`` va al usuario."""


class InjectorUnavailableError(InjectorError):
    """No hay inyector escuchando (no se arrancó con ``Inyector.bat`` ni ``make inyector``)."""


class InjectorSession:
    """Envío en curso: cada :meth:`send` manda una trama al túnel."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader = reader
        self._writer = writer
        self.sent = 0

    async def send(self, frame: bytes) -> None:
        """Manda una trama; espera a que el sistema acepte los bytes.

        :raises InjectorError: Si la trama está vacía o es demasiado grande,
            o si se perdió la conexión con el inyector.
        """
        if not 0 < len(frame) <= MAX_MESSAGE:
            raise InjectorError(f"La trama {self.sent + 1} mide {len(frame)} bytes; no se puede mandar.")
        try:
            self._writer.write(LENGTH.pack(len(frame)) + frame)
            await self._writer.drain()
        except ConnectionError as error:
            raise InjectorError("Se perdió la conexión con el inyector.") from error
        self.sent += 1

    async def finish(self) -> int:
        """Termina el envío y devuelve cuántas tramas mandó el inyector.

        :raises InjectorError: Si el inyector informa un error.
        """
        try:
            self._writer.write(LENGTH.pack(0))
            await self._writer.drain()
            reply = await _read_reply(self._reader)
        except (ConnectionError, asyncio.IncompleteReadError) as error:
            raise InjectorError("Se perdió la conexión con el inyector.") from error
        return int(reply.get("sent", 0))


async def _read_reply(reader: asyncio.StreamReader) -> dict[str, Any]:
    (length,) = LENGTH.unpack(await reader.readexactly(LENGTH.size))
    if length > MAX_MESSAGE:
        raise InjectorError("El inyector respondió algo que no se entiende.")
    try:
        reply = json.loads(await reader.readexactly(length))
    except ValueError as error:
        raise InjectorError("El inyector respondió algo que no se entiende.") from error
    if not reply.get("ok"):
        raise InjectorError(f"El inyector rechazó el envío: {reply.get('error', 'sin motivo')}")
    return reply


class InjectorClient:
    """Conecta con el inyector en ``host:port``.

    :param host: Dónde escucha el inyector, visto desde el backend (en
        Docker Desktop, ``host.docker.internal``).
    :param port: Puerto TCP del inyector.
    :param timeout: Segundos para conectar y para cada respuesta.
    """

    def __init__(self, host: str, port: int, timeout: float = 3.0) -> None:
        self.host = host
        self.port = port
        self._timeout = timeout

    async def _connect(self, request: dict[str, Any]) -> tuple[
        asyncio.StreamReader, asyncio.StreamWriter, dict[str, Any]
    ]:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), self._timeout
            )
        except (OSError, TimeoutError) as error:
            raise InjectorUnavailableError(
                f"El inyector no está en ejecución. Arráncalo {START_HINT} y vuelve a intentarlo."
            ) from error
        try:
            payload = json.dumps(request).encode()
            writer.write(LENGTH.pack(len(payload)) + payload)
            await writer.drain()
            reply = await asyncio.wait_for(_read_reply(reader), self._timeout)
        except BaseException as error:
            writer.close()
            if isinstance(error, (ConnectionError, asyncio.IncompleteReadError, TimeoutError)):
                raise InjectorUnavailableError(
                    f"El inyector no respondió. Reinícialo {START_HINT}."
                ) from error
            raise
        return reader, writer, reply

    async def ping(self) -> None:
        """Comprueba que el inyector responde.

        :raises InjectorUnavailableError: Si no hay inyector o no responde.
        :raises InjectorError: Si habla otra versión del protocolo.
        """
        _reader, writer, reply = await self._connect({"action": "ping"})
        writer.close()
        if reply.get("version") != PROTOCOL_VERSION:
            raise InjectorError(
                f"El inyector es de otra versión de ESCOMPack. Reinícialo {START_HINT}."
            )

    @asynccontextmanager
    async def session(
        self, target_host: str, target_port: int, source_port: int
    ) -> AsyncIterator[InjectorSession]:
        """Abre un envío hacia ``target_host:target_port`` desde ``source_port``.

        Al salir del bloque sin errores se llama a
        :meth:`InjectorSession.finish`; con un error (o una cancelación) la
        conexión solo se cierra.

        :raises InjectorError: Si el inyector no puede usar el puerto de origen.
        """
        reader, writer, _reply = await self._connect({
            "action": "send",
            "target_host": target_host,
            "target_port": target_port,
            "source_port": source_port,
        })
        session = InjectorSession(reader, writer)
        try:
            yield session
            await asyncio.wait_for(session.finish(), self._timeout)
        finally:
            writer.close()
