"""Pruebas del cliente de GNS3 con un transporte simulado."""

import json
from collections.abc import (
    AsyncIterator,
    Callable,
)

import httpx
import pytest

from app.services import(
    Gns3Client,
    Gns3Error,
    Gns3Settings,
)

pytestmark = pytest.mark.anyio


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> Gns3Client:
    settings = Gns3Settings(url="http://gns3.test")
    return Gns3Client(settings, transport=httpx.MockTransport(handler))


async def test_start_capture_sends_expected_request() -> None:
    seen: list[httpx.Request] = []

    def handler(resquest: httpx.Request) -> httpx.Response:
        seen.append(resquest)
        return httpx.Response(201, json={})

    async with _client(handler) as client:
        await client.start_capture("p1", "l1")

    assert seen[0].method == "POST"
    assert seen[0].url.path == "/v2/projects/p1/links/l1/start_capture"
    assert json.loads(seen[0].content) == {"data_link_type": "DLT_EN10MB"}


async def test_http_error_becomes_gns3_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "no existe"})

    async with _client(handler) as client:
        with pytest.raises(Gns3Error, match="404"):
            await client.get_version()


async def test_stream_pcap_yields_chunks_in_order() -> None:
    async def body() -> AsyncIterator[bytes]:
        yield b"ab"
        yield b"cd"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body())

    async with _client(handler) as client:
        chunks = [chunk async for chunk in client.stream_pcap("p1", "l1")]

    assert b"".join(chunks) == b"abcd"


async def test_stream_pcap_error_includes_server_message() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"message": "sin captura activa"})

    async with _client(handler) as client:
        with pytest.raises(Gns3Error, match="sin captura activa"):
            async for _ in client.stream_pcap("p1", "l1"):
                pass
