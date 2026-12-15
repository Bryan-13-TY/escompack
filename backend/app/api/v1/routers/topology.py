"""Endpoints para elegir proyecto y enlace de GNS3."""

from uuid import UUID

from fastapi import APIRouter

from app.api.v1.dependencies import TopologyDep
from app.schemas.topology import LinkInfo, ProjectInfo

router_topology = APIRouter(prefix="/api/gns3", tags=["Topologías"])


@router_topology.get("/projects")
async def list_projects(topology: TopologyDep) -> list[ProjectInfo]:
    """Lista los proyectos de GNS3 con su estado (abierto o cerrado)."""
    return await topology.list_projects()


@router_topology.post("/projects/{project_id}/open")
async def open_project(project_id: UUID, topology: TopologyDep) -> ProjectInfo:
    """Abre un proyecto cerrado."""
    return await topology.open_project(project_id)


@router_topology.get("/projects/{project_id}/links")
async def list_links(project_id: UUID, topology: TopologyDep) -> list[LinkInfo]:
    """Lista los enlaces de un proyecto abierto, listos para elegir."""
    return await topology.list_links(project_id)
