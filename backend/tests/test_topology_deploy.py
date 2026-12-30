"""Pruebas del despliegue de topologías en GNS3 (con un GNS3 falso)."""

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.topology_builder import router_topology_builder
from app.schemas.topology_builder import DeployRequest, DeployState
from app.services.gns3_client import Gns3Error
from app.services.topology_deploy import (
    DEFAULT_PROJECT_NAME,
    DeployBusyError,
    DeployNotFoundError,
    DeploySettings,
    InvalidTopologyError,
    MissingTemplateError,
    TopologyDeployError,
    TopologyDeployService,
    project_name,
)

pytestmark = pytest.mark.anyio

TEXT = """\
topologia "Red de prueba"
router R1
switch SW1
pc PC1
R1 f1/0 -- SW1 e0
PC1 -- SW1 e1
ip R1 f1/0 192.168.1.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
"""

TEMPLATES = [
    {"template_id": "t-router", "name": "c7200", "compute_id": "vm"},
    {"template_id": "t-switch", "name": "Ethernet switch", "compute_id": None},
    {"template_id": "t-hub", "name": "Ethernet hub", "compute_id": None},
    {"template_id": "t-vpcs", "name": "VPCS", "compute_id": None},
]


class FakeGns3:
    """GNS3 falso: registra las llamadas y puede fallar o esperar en una.

    :ivar fail_on: Nombre del método que lanza ``Gns3Error``.
    :ivar block_on: Nombre del método que espera a ``release``.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []
        self.projects = [{"name": "Red de prueba", "project_id": "viejo"}]
        self.templates = list(TEMPLATES)
        self.fail_on: str | None = None
        self.block_on: str | None = None
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self._nodes = 0
        self.drawings: list[str] = []
        self.placements: dict[str, tuple[int, int]] = {}

    async def _step(self, name: str, *args: Any) -> None:
        self.calls.append((name, *args))
        if self.block_on == name:
            self.entered.set()
            await self.release.wait()
        if self.fail_on == name:
            raise Gns3Error("GNS3 respondió 409: no se puede", status_code=409)

    async def list_projects(self) -> list[dict[str, Any]]:
        return self.projects

    async def list_templates(self) -> list[dict[str, Any]]:
        return self.templates

    async def create_project(
        self, name: str, *, show_interface_labels: bool = False
    ) -> dict[str, Any]:
        await self._step("create_project", name, show_interface_labels)
        return {"project_id": "nuevo", "name": name}

    async def create_node_from_template(
        self, project_id: str, template_id: str, placement: dict[str, Any]
    ) -> dict[str, Any]:
        await self._step("create_node", template_id, placement["name"], placement["compute_id"])
        self.placements[placement["name"]] = (placement["x"], placement["y"])
        self._nodes += 1
        node = {"node_id": f"n-{placement['name']}"}
        if template_id == "t-router":
            node["properties"] = {"dynamips_id": self._nodes + 6}
        return node

    async def write_node_file(self, project_id: str, node_id: str, path: str, content: str) -> None:
        await self._step("write_file", node_id, path, content.splitlines()[0])

    async def create_link(self, project_id: str, endpoints: list[dict[str, Any]]) -> dict[str, Any]:
        await self._step(
            "create_link",
            *[
                (end["node_id"], end["adapter_number"], end["port_number"], end["label"]["text"])
                for end in endpoints
            ],
        )
        return {"link_id": "l"}

    async def create_drawing(self, project_id: str, svg: str, x: int, y: int) -> dict[str, Any]:
        await self._step("create_drawing", svg.count("\n") + 1)
        self.drawings.append(svg)
        return {"drawing_id": "d"}

    async def start_nodes(self, project_id: str) -> None:
        await self._step("start_nodes", project_id)

    async def stop_nodes(self, project_id: str) -> None:
        await self._step("stop_nodes", project_id)

    async def close_project(self, project_id: str) -> None:
        await self._step("close_project", project_id)

    async def delete_project(self, project_id: str) -> None:
        await self._step("delete_project", project_id)


@pytest.fixture
def gns3() -> FakeGns3:
    return FakeGns3()


@pytest.fixture
def service(gns3: FakeGns3) -> TopologyDeployService:
    return TopologyDeployService(gns3, DeploySettings(compute_id="vm", max_routers=6))


async def _finish(service: TopologyDeployService, job_id: str) -> None:
    for _ in range(200):
        if service.job(job_id).state.is_final:
            return
        await asyncio.sleep(0)
    raise AssertionError("el despliegue no terminó")


def _names(gns3: FakeGns3) -> list[str]:
    return [call[0] for call in gns3.calls]


# --- Nombre del proyecto --------------------------------------------------

def test_project_name() -> None:
    assert project_name("Mi red", set()) == "Mi red"
    assert project_name(None, set()) == DEFAULT_PROJECT_NAME
    assert project_name("Mi red", {"Mi red", "Mi red (2)"}) == "Mi red (3)"
    assert project_name('a/b:c*"d', set()) == "a-b-c--d"
    assert project_name("///", set()) == "---"


def test_project_name_runs_out_of_suffixes() -> None:
    taken = {"X"} | {f"X ({n})" for n in range(2, 100)}
    with pytest.raises(TopologyDeployError):
        project_name("X", taken)


# --- Flujo completo -------------------------------------------------------

async def test_deploys_everything_in_order(service: TopologyDeployService, gns3: FakeGns3) -> None:
    started = await service.start(DeployRequest(text=TEXT))
    assert started.state is DeployState.CREATING
    # «Red de prueba» ya existe en GNS3.
    assert started.project_name == "Red de prueba (2)"
    # 3 nodos + 2 configuraciones + 2 enlaces + nota + arranque.
    assert started.total == 9

    await _finish(service, started.job_id)
    info = service.job(started.job_id)
    assert info.state is DeployState.FINISHED
    assert (info.done, info.total) == (9, 9)
    assert info.project_id == "nuevo"
    assert info.error is None
    assert info.finished_at is not None
    assert gns3.calls == [
        ("create_project", "Red de prueba (2)", True),
        ("create_node", "t-router", "R1", "vm"),
        ("write_file", "n-R1", "configs/i7_startup-config.cfg", "! Configuración generada por ESCOMPack"),
        ("create_node", "t-switch", "SW1", "vm"),
        ("create_node", "t-vpcs", "PC1", "vm"),
        ("write_file", "n-PC1", "startup.vpc", "set pcname PC1"),
        ("create_link", ("n-R1", 1, 0, "f1/0"), ("n-SW1", 0, 0, "e0")),
        ("create_link", ("n-PC1", 0, 0, "e0"), ("n-SW1", 0, 1, "e1")),
        ("create_drawing", 5),  # título + vacía + red + R1 + PC1
        ("start_nodes", "nuevo"),
    ]


async def test_without_starting_nodes(service: TopologyDeployService, gns3: FakeGns3) -> None:
    started = await service.start(DeployRequest(text=TEXT, start_nodes=False))
    await _finish(service, started.job_id)
    assert started.total == 8
    assert service.job(started.job_id).state is DeployState.FINISHED
    assert "start_nodes" not in _names(gns3)


async def test_builtin_templates_use_the_configured_compute(gns3: FakeGns3) -> None:
    gns3.templates[0] = {**TEMPLATES[0], "compute_id": "local"}
    service = TopologyDeployService(gns3, DeploySettings(compute_id="otra"))
    started = await service.start(DeployRequest(text=TEXT))
    await _finish(service, started.job_id)
    computes = [call[3] for call in gns3.calls if call[0] == "create_node"]
    assert computes == ["local", "otra", "otra"]


async def test_current_job(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.block_on = "start_nodes"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    current = service.current()
    assert current is not None
    assert current.state is DeployState.STARTING
    assert current.step == "Arrancando los nodos…"
    gns3.release.set()
    await _finish(service, started.job_id)
    assert service.current() is None


# --- Validación antes de crear --------------------------------------------

async def test_text_with_errors_creates_nothing(service: TopologyDeployService, gns3: FakeGns3) -> None:
    with pytest.raises(InvalidTopologyError) as info:
        await service.start(DeployRequest(text=TEXT + "ruter R9\nR1 osfp"))
    assert "tiene 2 errores (el primero, en la línea 9: No entiendo «ruter»" in str(info.value)
    assert gns3.calls == []


async def test_single_error_message(service: TopologyDeployService) -> None:
    with pytest.raises(InvalidTopologyError, match="tiene un error \\(el primero, en la topología"):
        await service.start(DeployRequest(text="# vacío"))


async def test_router_limit_comes_from_settings(gns3: FakeGns3) -> None:
    service = TopologyDeployService(gns3, DeploySettings(max_routers=1))
    with pytest.raises(InvalidTopologyError, match="hasta 1 routers"):
        await service.start(DeployRequest(text="router R1 R2"))


async def test_missing_template(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.templates = [t for t in TEMPLATES if t["name"] != "VPCS"]
    with pytest.raises(MissingTemplateError, match="Falta la plantilla «VPCS»"):
        await service.start(DeployRequest(text=TEXT))
    assert gns3.calls == []


async def test_only_needed_templates_are_required(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.templates = [t for t in TEMPLATES if t["name"] == "VPCS"]
    text = "pc PC1 PC2\nPC1 -- PC2\nip PC1 10.0.0.1/24\nip PC2 10.0.0.2/24"
    started = await service.start(DeployRequest(text=text))
    await _finish(service, started.job_id)
    assert service.job(started.job_id).state is DeployState.FINISHED


async def test_one_deployment_at_a_time(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.block_on = "create_project"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    with pytest.raises(DeployBusyError):
        await service.start(DeployRequest(text=TEXT))
    gns3.release.set()
    await _finish(service, started.job_id)


# --- Fallos y cancelación -------------------------------------------------

@pytest.mark.parametrize("method", ["create_node", "write_file", "create_link", "start_nodes"])
async def test_failure_removes_the_project(
    service: TopologyDeployService, gns3: FakeGns3, method: str
) -> None:
    gns3.fail_on = method
    started = await service.start(DeployRequest(text=TEXT))
    await _finish(service, started.job_id)
    info = service.job(started.job_id)
    assert info.state is DeployState.FAILED
    assert info.step == "No se pudo crear la topología."
    assert info.error is not None and "GNS3 rechazó una operación" in info.error
    assert "409" in info.error
    assert info.project_id is None
    assert _names(gns3)[-3:] == ["stop_nodes", "close_project", "delete_project"]


async def test_failure_creating_the_project_has_nothing_to_remove(
    service: TopologyDeployService, gns3: FakeGns3
) -> None:
    gns3.fail_on = "create_project"
    started = await service.start(DeployRequest(text=TEXT))
    await _finish(service, started.job_id)
    assert service.job(started.job_id).state is DeployState.FAILED
    assert _names(gns3) == ["create_project"]


async def test_error_names_the_step(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.fail_on = "create_link"
    started = await service.start(DeployRequest(text=TEXT))
    await _finish(service, started.job_id)
    error = service.job(started.job_id).error
    assert error is not None and "(Conectando R1 f1/0 con SW1 e0)" in error


async def test_failed_removal_warns(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.fail_on = "delete_project"
    gns3.block_on = "create_link"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    cancelling = asyncio.create_task(service.cancel(started.job_id))
    await asyncio.sleep(0)
    gns3.release.set()
    info = await cancelling
    assert info.state is DeployState.CANCELLED
    assert info.warning is not None and "bórralo a mano" in info.warning


async def test_cancel_removes_the_project(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.block_on = "create_link"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    info = await service.cancel(started.job_id)
    assert info.state is DeployState.CANCELLED
    assert info.step == "Cancelado; no quedó nada en GNS3."
    assert info.error is None
    assert info.project_id is None
    assert _names(gns3)[-3:] == ["stop_nodes", "close_project", "delete_project"]


async def test_cancel_during_removal_waits(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.fail_on = "create_link"
    gns3.block_on = "delete_project"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    cancelling = asyncio.create_task(service.cancel(started.job_id))
    await asyncio.sleep(0)
    gns3.release.set()
    info = await cancelling
    # El borrado no se interrumpió: el despliegue terminó como fallido.
    assert info.state is DeployState.FAILED
    assert _names(gns3)[-1] == "delete_project"


async def test_cancel_finished_job_does_nothing(service: TopologyDeployService, gns3: FakeGns3) -> None:
    started = await service.start(DeployRequest(text=TEXT))
    await _finish(service, started.job_id)
    calls = len(gns3.calls)
    assert (await service.cancel(started.job_id)).state is DeployState.FINISHED
    assert len(gns3.calls) == calls


async def test_aclose_cancels_the_active_job(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.block_on = "start_nodes"
    started = await service.start(DeployRequest(text=TEXT))
    await gns3.entered.wait()
    await service.aclose()
    assert service.job(started.job_id).state is DeployState.CANCELLED


async def test_unknown_job(service: TopologyDeployService) -> None:
    with pytest.raises(DeployNotFoundError):
        service.job("nada")


# --- API ------------------------------------------------------------------

async def _call(service: TopologyDeployService, method: str, url: str, **kwargs: Any) -> httpx.Response:
    app = FastAPI()
    app.state.topology_deploy_service = service
    app.include_router(router_topology_builder)
    register_error_handlers(app)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, url, **kwargs)


async def test_endpoint_flow(service: TopologyDeployService) -> None:
    started = await _call(service, "POST", "/api/topology-builder/deployments", json={"text": TEXT})
    assert started.status_code == 202
    job_id = started.json()["job_id"]
    await _finish(service, job_id)

    status = await _call(service, "GET", f"/api/topology-builder/deployments/{job_id}")
    current = await _call(service, "GET", "/api/topology-builder/deployments/current")
    cancel = await _call(service, "POST", f"/api/topology-builder/deployments/{job_id}/cancel")

    body = status.json()
    assert (body["state"], body["done"], body["total"]) == ("finished", 9, 9)
    assert body["project_name"] == "Red de prueba (2)"
    assert body["step"] == "Topología creada."
    assert current.json() is None
    assert cancel.json()["state"] == "finished"


@pytest.mark.parametrize(
    ("setup", "text", "code", "fragment"),
    [
        (None, "ruter R1", 422, "No entiendo «ruter»"),
        ("no_vpcs", TEXT, 409, "Falta la plantilla «VPCS»"),
    ],
)
async def test_endpoint_errors(
    service: TopologyDeployService, gns3: FakeGns3, setup: str | None, text: str, code: int, fragment: str
) -> None:
    if setup == "no_vpcs":
        gns3.templates = [t for t in TEMPLATES if t["name"] != "VPCS"]
    response = await _call(service, "POST", "/api/topology-builder/deployments", json={"text": text})
    assert response.status_code == code
    assert fragment in response.json()["detail"]


async def test_endpoint_busy_and_not_found(service: TopologyDeployService, gns3: FakeGns3) -> None:
    gns3.block_on = "create_project"
    first = await _call(service, "POST", "/api/topology-builder/deployments", json={"text": TEXT})
    await gns3.entered.wait()
    busy = await _call(service, "POST", "/api/topology-builder/deployments", json={"text": TEXT})
    missing = await _call(service, "GET", "/api/topology-builder/deployments/nada")
    gns3.release.set()
    await _finish(service, first.json()["job_id"])
    assert busy.status_code == 409
    assert missing.status_code == 404


async def test_without_addresses_there_is_no_note(
    service: TopologyDeployService, gns3: FakeGns3
) -> None:
    started = await service.start(DeployRequest(text="pc PC1\npc PC2\nPC1 -- PC2\n"))
    await _finish(service, started.job_id)
    assert started.total == 6  # 2 nodos + 2 scripts + 1 enlace + arranque, sin nota
    assert service.job(started.job_id).state is DeployState.FINISHED
    assert "create_drawing" not in _names(gns3)


async def test_deploy_uses_the_positions_given(
    service: TopologyDeployService, gns3: FakeGns3
) -> None:
    positions = {"R1": {"x": 400, "y": -120}}
    started = await service.start(DeployRequest(text=TEXT, positions=positions))
    await _finish(service, started.job_id)
    assert service.job(started.job_id).state is DeployState.FINISHED
    assert gns3.placements["R1"] == (400, -120)
