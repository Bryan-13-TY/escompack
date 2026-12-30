"""Endpoints del constructor de topologías.

Endpoints:
    - ``POST /parse``: analiza el texto de una topología y devuelve los
      equipos, enlaces, segmentos, posiciones, configuraciones y problemas.
    - ``GET  /catalog``: equipos que se pueden declarar y sus puertos.
    - ``POST /deployments``: crea la topología en GNS3 (responde 202).
    - ``GET  /deployments/current``: el despliegue en curso, o ``null``.
    - ``GET  /deployments/{id}``: avance de un despliegue.
    - ``POST /deployments/{id}/cancel``: lo detiene y borra el proyecto.

Analizar no toca GNS3: se puede llamar en cada pausa al escribir. Esas
funciones son síncronas (cálculo puro), así que FastAPI las corre en su
grupo de hilos sin bloquear el resto de la API.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.v1.dependencies import TopologyDeployDep
from app.core.config import AppSettings, get_app_settings
from app.schemas.topology_builder import (
    AnalysisOut,
    BuilderRequest,
    CatalogOut,
    DeployJobInfo,
    DeployRequest,
    as_tuples,
)
from app.services.topology_builder import analyze

router_topology_builder = APIRouter(
    prefix="/api/topology-builder", tags=["Constructor de topologías"]
)

SettingsDep = Annotated[AppSettings, Depends(get_app_settings)]


@router_topology_builder.post("/parse")
def parse_topology(request: BuilderRequest, settings: SettingsDep) -> AnalysisOut:
    """Analiza una topología escrita en el lenguaje descriptivo."""
    positions = as_tuples(request.positions)
    return AnalysisOut.of(analyze(request.text, settings.topology_max_routers, positions))


@router_topology_builder.get("/catalog")
def catalog(settings: SettingsDep) -> CatalogOut:
    """Equipos que admite el lenguaje (los instalados en GNS3) y sus límites."""
    return CatalogOut.build(settings.topology_max_routers)


@router_topology_builder.post("/deployments", status_code=status.HTTP_202_ACCEPTED)
async def start_deployment(request: DeployRequest, service: TopologyDeployDep) -> DeployJobInfo:
    """Valida el texto y empieza a crear la topología en un proyecto nuevo de GNS3."""
    return await service.start(request)


@router_topology_builder.get("/deployments/current")
async def current_deployment(service: TopologyDeployDep) -> DeployJobInfo | None:
    """El despliegue en curso, para retomarlo al recargar la página."""
    return service.current()


@router_topology_builder.get("/deployments/{job_id}")
async def get_deployment(job_id: str, service: TopologyDeployDep) -> DeployJobInfo:
    """Estado y avance de un despliegue."""
    return service.job(job_id)


@router_topology_builder.post("/deployments/{job_id}/cancel")
async def cancel_deployment(job_id: str, service: TopologyDeployDep) -> DeployJobInfo:
    """Cancela un despliegue y responde cuando ya se borró el proyecto incompleto."""
    return await service.cancel(job_id)
