"""Dependencias de FastAPI compartidas por los routers."""

from typing import Annotated

from fastapi import Depends, Request

from app.services.forwarding import ForwardingService
from app.services.gns3_connection import Gns3ConnectionService
from app.services.injector_client import InjectorClient
from app.services.manipulation import ManipulationService
from app.services.topology import TopologyService
from app.services.topology_deploy import TopologyDeployService


def get_topology_service(request: Request) -> TopologyService:
    """Dependencia: el servicio de topologías creado al arrancar."""
    return request.app.state.topology_service


TopologyDep = Annotated[TopologyService, Depends(get_topology_service)]


def get_manipulation_service(request: Request) -> ManipulationService:
    """Dependencia: el servicio de manipulación creado al arrancar."""
    return request.app.state.manipulation_service


ManipulationDep = Annotated[ManipulationService, Depends(get_manipulation_service)]


def get_forwarding_service(request: Request) -> ForwardingService:
    """Dependencia: el servicio de reenvío creado al arrancar."""
    return request.app.state.forwarding_service


ForwardingDep = Annotated[ForwardingService, Depends(get_forwarding_service)]


def get_injector(request: Request) -> InjectorClient:
    """Dependencia: el cliente del inyector creado al arrancar."""
    return request.app.state.injector


InjectorDep = Annotated[InjectorClient, Depends(get_injector)]


def get_topology_deploy_service(request: Request) -> TopologyDeployService:
    """Dependencia: el servicio de despliegue de topologías creado al arrancar."""
    return request.app.state.topology_deploy_service


TopologyDeployDep = Annotated[TopologyDeployService, Depends(get_topology_deploy_service)]


def get_gns3_connection(request: Request) -> Gns3ConnectionService:
    """Dependencia: el servicio de la conexión con GNS3 creado al arrancar."""
    return request.app.state.gns3_connection


Gns3ConnectionDep = Annotated[Gns3ConnectionService, Depends(get_gns3_connection)]
