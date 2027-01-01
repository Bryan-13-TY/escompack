"""Pruebas del inyector (``scripts/injector.py``) junto con su cliente.

Se levanta el inyector real en un puerto efímero de 127.0.0.1 y un socket
UDP hace de túnel del Cloud: se comprueba que las tramas llegan intactas,
en orden y desde el puerto de origen pedido (lo que exige uBridge).
"""

import asyncio
import importlib.util
import json
import socket
import struct
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest

from app.services.injector_client import (
    InjectorClient,
    InjectorError,
    InjectorUnavailableError,
)

pytestmark = pytest.mark.anyio

_SPEC = importlib.util.spec_from_file_location(
    "injector", Path(__file__).parents[1] / "scripts" / "injector.py"
)
injector = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(injector)


def _free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
async def server() -> AsyncIterator[int]:
    """Inyector escuchando en un puerto efímero; devuelve el puerto."""
    srv = await asyncio.start_server(injector.handle_client, "127.0.0.1", 0)
    async with srv:
        yield srv.sockets[0].getsockname()[1]


@pytest.fixture
def tunnel() -> Iterator[socket.socket]:
    """Socket UDP que hace de túnel del Cloud."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(2)
    yield sock
    sock.close()


async def _receive(sock: socket.socket, count: int) -> list[tuple[bytes, int]]:
    def read() -> list[tuple[bytes, int]]:
        return [
            (data, address[1])
            for data, address in (sock.recvfrom(70_000) for _ in range(count))
        ]

    return await asyncio.to_thread(read)


async def test_ping_answers_protocol_version(server: int) -> None:
    await InjectorClient("127.0.0.1", server).ping()


async def test_frames_arrive_in_order_from_the_source_port(
    server: int, tunnel: socket.socket
) -> None:
    source_port = _free_udp_port()
    frames = [bytes([index]) * (60 + index) for index in range(5)]
    client = InjectorClient("127.0.0.1", server)

    async with client.session("127.0.0.1", tunnel.getsockname()[1], source_port) as session:
        for frame in frames:
            await session.send(frame)

    received = await _receive(tunnel, len(frames))
    assert [data for data, _port in received] == frames
    assert {port for _data, port in received} == {source_port}
    assert session.sent == 5


async def test_busy_source_port_is_rejected(server: int, tunnel: socket.socket) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as busy:
        busy.bind(("", 0))
        client = InjectorClient("127.0.0.1", server)
        with pytest.raises(InjectorError, match="puerto UDP"):
            async with client.session(
                "127.0.0.1", tunnel.getsockname()[1], busy.getsockname()[1]
            ):
                pass


async def test_no_injector_is_reported_as_unavailable() -> None:
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
    with pytest.raises(InjectorUnavailableError, match="Inyector.bat.*make inyector"):
        await InjectorClient("127.0.0.1", port, timeout=1).ping()


async def test_empty_frame_is_not_sent(server: int, tunnel: socket.socket) -> None:
    client = InjectorClient("127.0.0.1", server)
    with pytest.raises(InjectorError, match="0 bytes"):
        async with client.session(
            "127.0.0.1", tunnel.getsockname()[1], _free_udp_port()
        ) as session:
            await session.send(b"")


async def _raw_exchange(port: int, payload: bytes) -> dict[str, object]:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(struct.pack("!I", len(payload)) + payload)
    await writer.drain()
    (length,) = struct.unpack("!I", await reader.readexactly(4))
    reply = json.loads(await reader.readexactly(length))
    writer.close()
    return reply


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"no es json", "JSON"),
        (b"[1, 2]", "objeto"),
        (b'{"action": "borrar"}', "desconocida"),
        (b'{"action": "send", "target_host": "127.0.0.1", "target_port": 0, '
         b'"source_port": 31500}', "target_port"),
        (b'{"action": "send", "target_port": 20500, "source_port": 31500}',
         "target_host"),
    ],
)
async def test_bad_requests_get_an_error_reply(
    server: int, payload: bytes, message: str
) -> None:
    reply = await _raw_exchange(server, payload)

    assert reply["ok"] is False
    assert message in reply["error"]


def test_encode_message_rejects_oversized_payload() -> None:
    with pytest.raises(injector.ProtocolError):
        injector.encode_message(b"x" * (injector.MAX_MESSAGE + 1))
