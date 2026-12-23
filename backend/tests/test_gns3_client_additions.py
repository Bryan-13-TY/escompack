"""Pruebas de los métodos nuevos de Gns3Client."""

from collections.abc import Callable

import httpx
import pytest

from app.services.gns3_client import Gns3Client, Gns3Error, Gns3Settings

pytestmark = pytest.mark.anyio


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> Gns3Client:
    settings = Gns3Settings(url="http://gns3.test")
    return Gns3Client(settings, transport=httpx.MockTransport(handler))


async def test_error_keeps_status_code() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "no existe"})

    async with _client(handler) as client:
        with pytest.raises(Gns3Error) as info:
            await client.get_project("p1")

    assert info.value.status_code == 404


async def test_network_error_has_no_status_code() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sin conexión")

    async with _client(handler) as client:
        with pytest.raises(Gns3Error) as info:
            await client.list_projects()

    assert info.value.status_code is None


async def test_open_project_posts_to_open_endpoint() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"status": "opened"})

    async with _client(handler) as client:
        project = await client.open_project("p1")

    assert (seen[0].method, seen[0].url.path) == ("POST", "/v2/projects/p1/open")
    assert project["status"] == "opened"


async def test_list_nodes_requests_project_nodes() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/projects/p1/nodes"
        return httpx.Response(200, json=[{"node_id": "n1"}])

    async with _client(handler) as client:
        assert await client.list_nodes("p1") == [{"node_id": "n1"}]


async def test_node_and_link_methods_hit_their_endpoints() -> None:
    seen: list[tuple[str, str, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.content))
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(201, json={"node_id": "n1", "link_id": "l1"})

    async with _client(handler) as client:
        node = await client.create_node("p1", {"name": "Cloud", "node_type": "cloud"})
        link = await client.create_link("p1", [{"node_id": "n1"}, {"node_id": "n2"}])
        await client.start_node("p1", "n1")
        await client.delete_node("p1", "n1")

    assert (node["node_id"], link["link_id"]) == ("n1", "l1")
    assert [(method, path) for method, path, _body in seen] == [
        ("POST", "/v2/projects/p1/nodes"),
        ("POST", "/v2/projects/p1/links"),
        ("POST", "/v2/projects/p1/nodes/n1/start"),
        ("DELETE", "/v2/projects/p1/nodes/n1"),
    ]
    assert b'"nodes"' in seen[1][2]
