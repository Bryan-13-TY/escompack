"""Pruebas del servicio de topologías con un GNS3 simulado."""

from uuid import UUID, uuid4

import pytest

from app.services.topology import (
    LinkCapturingError,
    LinkNotFoundError,
    NodesNotStartedError,
    ProjectBusyError,
    ProjectClosedError,
    ProjectNotFoundError,
    TopologyService,
)
from tests.fakes import (
    SAMPLE_LINK_A,
    SAMPLE_LINK_B,
    SAMPLE_PROJECT_ID,
    FakeTopologySource,
    build_sample_source,
)

pytestmark = pytest.mark.anyio

PROJECT = UUID(SAMPLE_PROJECT_ID)


async def test_projects_are_sorted_by_name_ignoring_case() -> None:
    projects = [
        {"project_id": str(uuid4()), "name": "zeta", "status": "closed"},
        {"project_id": str(uuid4()), "name": "Alfa", "status": "opened"},
    ]
    service = TopologyService(FakeTopologySource(projects, {}, {}))

    result = await service.list_projects()

    assert [(p.name, p.status) for p in result] == [("Alfa", "opened"), ("zeta", "closed")]


async def test_links_have_readable_labels() -> None:
    service = TopologyService(build_sample_source())

    links = await service.list_links(PROJECT)

    assert [link.label for link in links] == ["PC1 e0 ↔ SW1 e0", "PC2 e0 ↔ SW1 e1"]
    assert all(link.capturable and link.blocked_reason is None for link in links)


async def test_link_with_stopped_node_is_blocked() -> None:
    service = TopologyService(build_sample_source(pc2_status="stopped"))

    link_a, link_b = await service.list_links(PROJECT)

    assert link_a.capturable
    assert not link_b.capturable
    assert "PC2" in link_b.blocked_reason


async def test_capturing_link_is_blocked() -> None:
    service = TopologyService(build_sample_source(capturing=True))

    link_a, _ = await service.list_links(PROJECT)

    assert not link_a.capturable
    assert "captura activa" in link_a.blocked_reason


async def test_closed_project_cannot_list_links() -> None:
    service = TopologyService(build_sample_source(status="closed"))

    with pytest.raises(ProjectClosedError, match="Lab"):
        await service.list_links(PROJECT)


async def test_open_project_opens_it() -> None:
    source = build_sample_source(status="closed")
    service = TopologyService(source)

    project = await service.open_project(PROJECT)

    assert project.status == "opened"
    assert source.opened == [SAMPLE_PROJECT_ID]


async def test_open_unknown_project_fails_without_opening() -> None:
    source = build_sample_source()
    service = TopologyService(source)

    with pytest.raises(ProjectNotFoundError):
        await service.open_project(uuid4())
    assert source.opened == []


async def test_ensure_capturable_accepts_a_ready_link() -> None:
    service = TopologyService(build_sample_source())

    await service.ensure_capturable(PROJECT, UUID(SAMPLE_LINK_A))


@pytest.mark.parametrize(
    ("source_kwargs", "link_id", "error"),
    [
        ({"status": "closed"}, SAMPLE_LINK_A, ProjectClosedError),
        ({"pc2_status": "stopped"}, SAMPLE_LINK_B, NodesNotStartedError),
        ({"capturing": True}, SAMPLE_LINK_A, LinkCapturingError),
        ({}, str(uuid4()), LinkNotFoundError),
    ],
    ids=["closed", "stopped-node", "capturing", "unknown-link"],
)
async def test_ensure_capturable_rejects(
    source_kwargs: dict, link_id: str, error: type[Exception]
) -> None:
    service = TopologyService(build_sample_source(**source_kwargs))

    with pytest.raises(error):
        await service.ensure_capturable(PROJECT, UUID(link_id))


async def test_ensure_capturable_unknown_project() -> None:
    service = TopologyService(build_sample_source())

    with pytest.raises(ProjectNotFoundError):
        await service.ensure_capturable(uuid4(), uuid4())


async def test_close_project_stops_nodes_then_closes() -> None:
    source = build_sample_source()
    service = TopologyService(source)

    project = await service.close_project(PROJECT)

    assert project.status == "closed"
    assert source.calls == [("stop_nodes", SAMPLE_PROJECT_ID), ("close", SAMPLE_PROJECT_ID)]


async def test_close_closed_project_does_nothing() -> None:
    source = build_sample_source(status="closed")

    project = await TopologyService(source).close_project(PROJECT)

    assert project.status == "closed"
    assert source.calls == []


async def test_close_project_with_active_capture_is_refused() -> None:
    source = build_sample_source(capturing=True)

    with pytest.raises(ProjectBusyError, match="captura activa"):
        await TopologyService(source).close_project(PROJECT)
    assert source.calls == []
    assert source.projects[SAMPLE_PROJECT_ID]["status"] == "opened"


async def test_close_unknown_project() -> None:
    with pytest.raises(ProjectNotFoundError):
        await TopologyService(build_sample_source()).close_project(uuid4())
