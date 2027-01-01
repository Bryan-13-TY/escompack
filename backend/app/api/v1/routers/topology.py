"""Endpoints para elegir proyecto y enlace de GNS3 y configurar la conexión."""

from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter

from app.api.v1.dependencies import Gns3ConnectionDep, TopologyDep
from app.schemas.gns3_connection import (
    Gns3ConnectionCheck,
    Gns3ConnectionOut,
    Gns3ConnectionSaved,
    Gns3ConnectionUpdate,
)
from app.schemas.topology import Gns3Status, LinkInfo, ProjectInfo

router_topology = APIRouter(prefix="/api/gns3", tags=["Topologías"])


@router_topology.get("/status")
async def gns3_status(topology: TopologyDep) -> Gns3Status:
    """Indica si el backend se comunica con GNS3 y su versión.

    Si GNS3 no está abierto o rechaza el usuario y la contraseña,
    responde 502 con el motivo (ver `error_handlers`).
    """
    return await topology.status()


@router_topology.get("/connection")
async def get_connection(connection: Gns3ConnectionDep) -> Gns3ConnectionOut:
    """URL y usuario con que el backend se conecta a GNS3, sin la contraseña."""
    return Gns3ConnectionOut(**asdict(connection.info()))


@router_topology.put("/connection")
async def update_connection(
    body: Gns3ConnectionUpdate, connection: Gns3ConnectionDep
) -> Gns3ConnectionSaved:
    """Prueba y guarda la conexión con GNS3 (contraseña cifrada).

    Responde 422 si GNS3 rechaza el usuario o la contraseña, si en la URL
    hay otro servicio o si no es GNS3 2.2; en esos casos no se guarda nada.
    Si GNS3 no responde, se guarda y `check.reachable` es `false`.
    """
    info, check = await connection.update(body.url, body.user or None, body.password)
    return Gns3ConnectionSaved(
        connection=Gns3ConnectionOut(**asdict(info)),
        check=Gns3ConnectionCheck(**asdict(check)),
    )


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
