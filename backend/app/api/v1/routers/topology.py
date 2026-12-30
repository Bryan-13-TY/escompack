"""Endpoints para elegir proyecto y enlace de GNS3."""

from uuid import UUID

from fastapi import APIRouter

from app.api.v1.dependencies import TopologyDep
from app.schemas.topology import Gns3Status, LinkInfo, ProjectInfo

router_topology = APIRouter(prefix="/api/gns3", tags=["Topologías"])


@router_topology.get("/status")
async def gns3_status(topology: TopologyDep) -> Gns3Status:
    """Indica si el backend se comunica con GNS3 y su versión.

    Si GNS3 no está abierto o rechaza el usuario y la contraseña de
    `backend/.env`, responde 502 (ver `error_handlers`).
    """
    return await topology.status()


@router_topology.get("/projects")
async def list_projects(topology: TopologyDep) -> list[ProjectInfo]:
    """Lista los proyectos de GNS3 con su estado (abierto o cerrado)."""
    return await topology.list_projects()


@router_topology.post("/projects/{project_id}/open")
async def open_project(project_id: UUID, topology: TopologyDep) -> ProjectInfo:
    """Abre un proyecto cerrado."""
    return await topology.open_project(project_id)


@router_topology.post("/projects/{project_id}/close")
async def close_project(project_id: UUID, topology: TopologyDep) -> ProjectInfo:
    """Detiene los nodos y cierra un proyecto abierto.

    Responde 409 si algún enlace del proyecto tiene una captura activa.
    """
    return await topology.close_project(project_id)


@router_topology.get("/projects/{project_id}/links")
async def list_links(project_id: UUID, topology: TopologyDep) -> list[LinkInfo]:
    """Lista los enlaces de un proyecto abierto, listos para elegir."""
    return await topology.list_links(project_id)
