"""Dependencias de FastAPI compartidas por los routers."""

from typing import Annotated

from fastapi import Depends, Request

from app.services.manipulation import ManipulationService
from app.services.topology import TopologyService


def get_topology_service(request: Request) -> TopologyService:
    """Dependencia: el servicio de topologías creado al arrancar."""
    return request.app.state.topology_service


TopologyDep = Annotated[TopologyService, Depends(get_topology_service)]


def get_manipulation_service(request: Request) -> ManipulationService:
    """Dependencia: el servicio de manipulación creado al arrancar."""
    return request.app.state.manipulation_service


ManipulationDep = Annotated[ManipulationService, Depends(get_manipulation_service)]
