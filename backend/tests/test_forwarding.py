"""Pruebas del servicio de reenvío y de su API, con GNS3 e inyector simulados."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.forwarding import router_forwarding
from app.schemas.forwarding import ForwardRequest, JobState, TimingMode
from app.services.forwarding import (
    TEMP_CLOUD_NAME,
    ForwardingBusyError,
    ForwardingService,
    ForwardingSettings,
    InvalidSelectionError,
    JobNotFoundError,
    TargetNotFoundError,
    TargetUnavailableError,
    UnsupportedCaptureError,
    parse_selection,
    schedule,
)
from app.services.gns3_client import Gns3Error
from app.services.injector_client import InjectorError, InjectorUnavailableError
from app.services.manipulation import CapturePackets, CaptureNotFoundError
from app.services.pcap_stream import RawPacket
from app.services.topology import ProjectClosedError, ProjectNotFoundError

pytestmark = pytest.mark.anyio

PROJECT = "11111111-1111-1111-1111-111111111111"
PC1 = "22222222-2222-2222-2222-222222222222"
SW1 = "33333333-3333-3333-3333-333333333333"
CLOUD = "44444444-4444-4444-4444-444444444444"
SETTINGS = ForwardingSettings(
    compute_id="local", tunnel_host="127.0.0.1", cloud_port=20500,
    source_port=31500, settle_seconds=0.5,
)


def _packet(second: float, payload: bytes) -> RawPacket:
    return RawPacket(
        timestamp_ns=int(second * 1_000_000_000),
        captured_length=len(payload),
        original_length=len(payload),
        data=payload,
    )


PACKETS = [_packet(10.0, b"A" * 60), _packet(10.5, b"B" * 60),
           _packet(12.0, b"C" * 60), _packet(11.0, b"D" * 60)]


# --- Dobles --------------------------------------------------------------

def _port(adapter: int, name: str, link_type: str = "ethernet") -> dict[str, Any]:
    return {"adapter_number": adapter, "port_number": 0, "name": name,
            "short_name": f"e{adapter}", "link_type": link_type}


@dataclass
class FakeGns3:
    """GNS3 en memoria: un proyecto con PC1 (e0 enlazado, e1 libre) y SW1."""

    status: str = "opened"
    nodes: list[dict[str, Any]] = field(default_factory=lambda: [
        {"node_id": PC1, "name": "PC1", "node_type": "qemu", "status": "started",
         "x": 100, "y": 50,
         "ports": [_port(0, "Ethernet0"), _port(1, "Ethernet1"), _port(2, "Serial0", "serial")]},
        {"node_id": SW1, "name": "SW1", "node_type": "ethernet_switch", "status": "stopped",
         "ports": [_port(0, "Ethernet0")]},
        {"node_id": "nat-1", "name": "NAT1", "node_type": "nat", "status": "started",
         "ports": [_port(0, "nat0")]},
    ])
    links: list[dict[str, Any]] = field(default_factory=lambda: [
        {"link_id": "l1", "nodes": [
            {"node_id": PC1, "adapter_number": 0, "port_number": 0},
            {"node_id": SW1, "adapter_number": 0, "port_number": 0},
        ]},
    ])
    calls: list[tuple[str, ...]] = field(default_factory=list)
    fail_link: bool = False
    fail_delete: bool = False

    async def get_project(self, project_id: str) -> dict[str, Any]:
        if project_id != PROJECT:
            raise Gns3Error("no existe", status_code=404)
        return {"project_id": PROJECT, "name": "Lab", "status": self.status}

    async def list_nodes(self, project_id: str) -> list[dict[str, Any]]:
        return list(self.nodes)

    async def list_links(self, project_id: str) -> list[dict[str, Any]]:
        return list(self.links)

    async def create_node(self, project_id: str, node: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("create_node", node["name"]))
        self.created = node
        created = {**node, "node_id": CLOUD}
        self.nodes.append(created)
        return created

    async def create_link(self, project_id: str, endpoints: list[dict[str, Any]]) -> dict:
        self.calls.append(("create_link",))
        if self.fail_link:
            raise Gns3Error("puerto ocupado", status_code=409)
        self.link_endpoints = endpoints
        return {"link_id": "temp"}

    async def start_node(self, project_id: str, node_id: str) -> None:
        self.calls.append(("start_node", node_id))

    async def delete_node(self, project_id: str, node_id: str) -> None:
        self.calls.append(("delete_node", node_id))
        if self.fail_delete:
            raise Gns3Error("bloqueado", status_code=409)
        self.nodes = [node for node in self.nodes if node["node_id"] != node_id]


@dataclass
class FakeSession:
    frames: list[bytes]
    fail_at: int | None

    async def send(self, frame: bytes) -> None:
        if self.fail_at is not None and len(self.frames) == self.fail_at:
            raise InjectorError("Se perdió la conexión con el inyector.")
        self.frames.append(frame)


@dataclass
class FakeInjector:
    running: bool = True
    fail_at: int | None = None
    frames: list[bytes] = field(default_factory=list)
    opened: list[tuple[str, int, int]] = field(default_factory=list)

    async def ping(self) -> None:
        if not self.running:
            raise InjectorUnavailableError("El inyector no está en ejecución.")

    @asynccontextmanager
    async def session(self, host: str, target: int, source: int) -> AsyncIterator[FakeSession]:
        self.opened.append((host, target, source))
        yield FakeSession(self.frames, self.fail_at)


@dataclass
class FakePackets:
    link_type: int = 1

    async def packets(self, capture_id: str) -> CapturePackets:
        if capture_id != "cap":
            raise CaptureNotFoundError("La captura no existe.")
        return CapturePackets("lab.pcap", self.link_type, PACKETS)


class FakeClock:
    """Reloj que solo avanza al dormir: hace deterministas los tiempos."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(round(seconds, 6))
        self.now += seconds
        await asyncio.sleep(0)


@dataclass
class Setup:
    service: ForwardingService
    gns3: FakeGns3
    injector: FakeInjector
    clock: FakeClock


@pytest.fixture
def setup() -> Setup:
    gns3, injector, clock = FakeGns3(), FakeInjector(), FakeClock()
    service = ForwardingService(
        gns3, FakePackets(), injector, SETTINGS, sleep=clock.sleep, clock=clock,
        now=lambda: datetime(2026, 12, 22, tzinfo=UTC),
    )
    return Setup(service, gns3, injector, clock)


def _request(**overrides: Any) -> ForwardRequest:
    values: dict[str, Any] = {
        "capture_id": "cap", "project_id": PROJECT, "node_id": PC1,
        "adapter_number": 1, "port_number": 0,
    }
    return ForwardRequest(**(values | overrides))


async def _wait(service: ForwardingService, job_id: str) -> None:
    task = service._jobs[job_id].task
    assert task is not None
    await asyncio.wait({task})


# --- Selección y ritmo ---------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, list(range(1, 11))),
        ("  ", list(range(1, 11))),
        ("1-3, 7", [1, 2, 3, 7]),
        ("7 2,2 1-2", [1, 2, 7]),
        ("4-4", [4]),
    ],
)
def test_parse_selection(text: str | None, expected: list[int]) -> None:
    assert parse_selection(text, 10) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("a", "no es un número"),
        ("1-", "no es un número"),
        ("-3", "no es un número"),
        ("1-2-3", "no es un número"),
        ("5-3", "al revés"),
        ("0", "se sale"),
        ("9-11", "se sale"),
    ],
)
def test_parse_selection_errors(text: str, message: str) -> None:
    with pytest.raises(InvalidSelectionError, match=message):
        parse_selection(text, 10)


def test_parse_selection_of_empty_capture() -> None:
    with pytest.raises(InvalidSelectionError, match="no tiene paquetes"):
        parse_selection(None, 0)


def test_schedule_original_repeats_gaps_and_ignores_backwards_clock() -> None:
    assert schedule(PACKETS, TimingMode.ORIGINAL, 0) == [0.0, 0.5, 2.0, 2.0]


def test_schedule_fixed_interval() -> None:
    assert schedule(PACKETS[:3], TimingMode.INTERVAL, 250) == [0.0, 0.25, 0.5]


# --- Destinos ------------------------------------------------------------

async def test_targets_list_ethernet_ports_with_their_state(setup: Setup) -> None:
    targets = await setup.service.targets(PROJECT)

    assert [target.name for target in targets] == ["PC1", "SW1"]  # sin el NAT
    pc1, sw1 = targets
    assert pc1.started and not sw1.started
    assert [(port.name, port.free) for port in pc1.ports] == [
        ("Ethernet0", False), ("Ethernet1", True),
    ]  # el serial no aparece


async def test_targets_hide_temporary_clouds(setup: Setup) -> None:
    setup.gns3.nodes.append({"node_id": "x", "name": TEMP_CLOUD_NAME, "node_type": "cloud",
                             "ports": [_port(0, "Reenvío")]})

    names = [target.name for target in await setup.service.targets(PROJECT)]

    assert TEMP_CLOUD_NAME not in names


async def test_targets_require_open_project(setup: Setup) -> None:
    setup.gns3.status = "closed"
    with pytest.raises(ProjectClosedError):
        await setup.service.targets(PROJECT)
    with pytest.raises(ProjectNotFoundError):
        await setup.service.targets("99999999-9999-9999-9999-999999999999")


# --- Reenvío -------------------------------------------------------------

async def test_forward_builds_tunnel_sends_and_cleans_up(setup: Setup) -> None:
    info = await setup.service.start(_request(selection="1-3"))
    assert (info.state, info.total, info.target) == (JobState.PREPARING, 3, "PC1 Ethernet1")
    assert info.estimated_seconds == 2.0

    await _wait(setup.service, info.job_id)

    final = setup.service.job(info.job_id)
    assert (final.state, final.sent, final.error) == (JobState.FINISHED, 3, None)
    assert setup.injector.frames == [b"A" * 60, b"B" * 60, b"C" * 60]
    assert setup.injector.opened == [("127.0.0.1", 20500, 31500)]
    # Espera para uBridge y luego las pausas originales.
    assert setup.clock.sleeps == [0.5, 0.5, 1.5]
    tunnel = setup.gns3.created["properties"]["ports_mapping"][0]
    assert (tunnel["type"], tunnel["lport"], tunnel["rhost"], tunnel["rport"]) == (
        "udp", 20500, "127.0.0.1", 31500)
    assert setup.gns3.created["compute_id"] == "local"
    assert setup.gns3.link_endpoints[1] == {
        "node_id": PC1, "adapter_number": 1, "port_number": 0}
    assert setup.gns3.calls == [
        ("create_node", TEMP_CLOUD_NAME), ("create_link",), ("start_node", CLOUD),
        ("delete_node", CLOUD),
    ]
    assert final.finished_at is not None


async def test_forward_with_fixed_interval(setup: Setup) -> None:
    info = await setup.service.start(
        _request(timing=TimingMode.INTERVAL, interval_ms=100)
    )
    await _wait(setup.service, info.job_id)

    assert setup.clock.sleeps == [0.5, 0.1, 0.1, 0.1]
    assert len(setup.injector.frames) == 4


async def test_forward_removes_leftover_clouds_first(setup: Setup) -> None:
    setup.gns3.nodes.append({"node_id": "viejo", "name": f"{TEMP_CLOUD_NAME}1",
                             "node_type": "cloud", "ports": []})

    info = await setup.service.start(_request())
    await _wait(setup.service, info.job_id)

    assert setup.gns3.calls[0] == ("delete_node", "viejo")


@pytest.mark.parametrize(
    ("overrides", "error", "message"),
    [
        ({"node_id": "99999999-9999-9999-9999-999999999999"}, TargetNotFoundError, "no existe"),
        ({"adapter_number": 7}, TargetNotFoundError, "no tiene ese puerto"),
        ({"adapter_number": 0}, TargetUnavailableError, "ya tiene un enlace"),
        ({"adapter_number": 2}, TargetUnavailableError, "no es un puerto Ethernet"),
        ({"node_id": SW1, "adapter_number": 0}, TargetUnavailableError, "ya tiene un enlace"),
        ({"selection": "9"}, InvalidSelectionError, "se sale"),
    ],
)
async def test_forward_validates_before_creating_anything(
    setup: Setup, overrides: dict[str, Any], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        await setup.service.start(_request(**overrides))
    assert setup.gns3.calls == []
    assert setup.service.current() is None


async def test_forward_requires_started_node(setup: Setup) -> None:
    setup.gns3.links.clear()
    with pytest.raises(TargetUnavailableError, match="Inicia «SW1»"):
        await setup.service.start(_request(node_id=SW1, adapter_number=0))


async def test_forward_requires_ethernet_capture(setup: Setup) -> None:
    setup.service._packets = FakePackets(link_type=105)
    with pytest.raises(UnsupportedCaptureError):
        await setup.service.start(_request())


async def test_forward_requires_injector(setup: Setup) -> None:
    setup.injector.running = False
    with pytest.raises(InjectorUnavailableError):
        await setup.service.start(_request())
    assert setup.gns3.calls == []


async def test_only_one_forward_at_a_time(setup: Setup) -> None:
    info = await setup.service.start(_request())
    with pytest.raises(ForwardingBusyError):
        await setup.service.start(_request())
    assert setup.service.current().job_id == info.job_id
    await _wait(setup.service, info.job_id)
    assert setup.service.current() is None


async def test_injector_failure_marks_job_failed_and_cleans_up(setup: Setup) -> None:
    setup.injector.fail_at = 2

    info = await setup.service.start(_request())
    await _wait(setup.service, info.job_id)

    final = setup.service.job(info.job_id)
    assert (final.state, final.sent) == (JobState.FAILED, 2)
    assert "inyector" in final.error
    assert setup.gns3.calls[-1] == ("delete_node", CLOUD)


async def test_link_failure_deletes_the_cloud(setup: Setup) -> None:
    setup.gns3.fail_link = True

    info = await setup.service.start(_request())
    await _wait(setup.service, info.job_id)

    final = setup.service.job(info.job_id)
    assert final.state is JobState.FAILED
    assert "GNS3 rechazó" in final.error
    assert setup.gns3.calls.count(("delete_node", CLOUD)) == 1


async def test_failed_cleanup_leaves_a_warning(setup: Setup) -> None:
    setup.gns3.fail_delete = True

    info = await setup.service.start(_request())
    await _wait(setup.service, info.job_id)

    final = setup.service.job(info.job_id)
    assert final.state is JobState.FINISHED
    assert TEMP_CLOUD_NAME in final.warning


async def test_cancel_stops_sending_and_cleans_up() -> None:
    gns3, injector = FakeGns3(), FakeInjector()
    service = ForwardingService(
        gns3, FakePackets(), injector, ForwardingSettings(settle_seconds=0)
    )
    info = await service.start(_request(timing=TimingMode.INTERVAL, interval_ms=60_000))
    while not injector.frames:  # el primero sale enseguida; el segundo tarda 60 s
        await asyncio.sleep(0.01)

    cancelled = await service.cancel(info.job_id)

    assert (cancelled.state, cancelled.sent) == (JobState.CANCELLED, 1)
    assert gns3.calls[-1] == ("delete_node", CLOUD)
    assert (await service.cancel(info.job_id)).state is JobState.CANCELLED


async def test_state_is_final_only_after_the_cloud_is_deleted(setup: Setup) -> None:
    release = asyncio.Event()
    deleting = asyncio.Event()
    original_delete = setup.gns3.delete_node

    async def slow_delete(project_id: str, node_id: str) -> None:
        deleting.set()
        await release.wait()
        await original_delete(project_id, node_id)

    setup.gns3.delete_node = slow_delete
    info = await setup.service.start(_request())
    await deleting.wait()

    # Mientras se borra: sigue activo (no se acepta otro) y cancelar no
    # interrumpe el borrado.
    assert setup.service.current() is not None
    cancelling = asyncio.create_task(setup.service.cancel(info.job_id))
    await asyncio.sleep(0)
    release.set()
    final = await cancelling

    assert (final.state, final.sent) == (JobState.FINISHED, 4)
    assert setup.gns3.calls[-1] == ("delete_node", CLOUD)
    assert final.finished_at is not None


async def test_unknown_job(setup: Setup) -> None:
    with pytest.raises(JobNotFoundError):
        setup.service.job("nada")


# --- API -----------------------------------------------------------------

async def _call(setup: Setup, method: str, url: str, **kwargs: Any) -> httpx.Response:
    app = FastAPI()
    app.state.forwarding_service = setup.service
    app.state.injector = setup.injector
    app.include_router(router_forwarding)
    register_error_handlers(app)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, url, **kwargs)


def _body(**overrides: Any) -> dict[str, Any]:
    return _request(**overrides).model_dump(mode="json")


async def test_endpoint_flow(setup: Setup) -> None:
    started = await _call(setup, "POST", "/api/forwarding/jobs", json=_body(selection="2"))
    assert started.status_code == 202
    job_id = started.json()["job_id"]

    await _wait(setup.service, job_id)
    status = await _call(setup, "GET", f"/api/forwarding/jobs/{job_id}")
    current = await _call(setup, "GET", "/api/forwarding/jobs/current")
    cancel = await _call(setup, "POST", f"/api/forwarding/jobs/{job_id}/cancel")

    assert status.json()["state"] == "finished"
    assert status.json()["sent"] == 1
    assert current.json() is None
    assert cancel.json()["state"] == "finished"


async def test_endpoint_targets(setup: Setup) -> None:
    response = await _call(setup, "GET", f"/api/forwarding/projects/{PROJECT}/targets")

    assert response.status_code == 200
    assert response.json()[0]["ports"][1] == {
        "adapter_number": 1, "port_number": 0, "name": "Ethernet1", "free": True}


@pytest.mark.parametrize(
    ("prepare", "body", "code"),
    [
        (None, {"selection": "x"}, 422),
        (None, {"capture_id": "otra"}, 404),
        (None, {"adapter_number": 0}, 409),
        (None, {"interval_ms": -1}, 422),
        ("closed", {}, 409),
        ("no_injector", {}, 503),
    ],
)
async def test_endpoint_errors(
    setup: Setup, prepare: str | None, body: dict[str, Any], code: int
) -> None:
    if prepare == "closed":
        setup.gns3.status = "closed"
    if prepare == "no_injector":
        setup.injector.running = False
    payload = _body() | body

    response = await _call(setup, "POST", "/api/forwarding/jobs", json=payload)

    assert response.status_code == code
    assert response.json()["detail"]


async def test_endpoint_injector_status(setup: Setup) -> None:
    assert (await _call(setup, "GET", "/api/forwarding/injector")).json() == {"running": True}
    setup.injector.running = False
    response = await _call(setup, "GET", "/api/forwarding/injector")
    assert response.status_code == 503
    assert "inyector" in response.json()["detail"]


async def test_endpoint_unknown_job(setup: Setup) -> None:
    response = await _call(setup, "GET", "/api/forwarding/jobs/nada")
    assert response.status_code == 404
