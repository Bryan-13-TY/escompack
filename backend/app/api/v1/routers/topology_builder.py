"""Endpoints del constructor de topologías.

Endpoints:
    - ``POST /parse``: analiza el texto de una topología y devuelve los
      equipos, enlaces, segmentos, posiciones, configuraciones y problemas.
    - ``GET  /catalog``: equipos que se pueden declarar y sus puertos.
    - ``GET  /requirements``: plantillas que le faltan a GNS3 e imagen del
      c7200 disponible para descargar.
    - ``GET  /router-image``: descarga la imagen de IOS del c7200.
    - ``POST /deployments``: crea la topología en GNS3 (responde 202).
    - ``GET  /deployments/current``: el despliegue en curso, o ``null``.
    - ``GET  /deployments/{id}``: avance de un despliegue.
    - ``POST /deployments/{id}/cancel``: lo detiene y borra el proyecto.

Analizar no toca GNS3: se puede llamar en cada pausa al escribir. Esas
funciones son síncronas (cálculo puro), así que FastAPI las corre en su
grupo de hilos sin bloquear el resto de la API.
"""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from app.api.v1.dependencies import TopologyDeployDep
from app.core.config import AppSettings, get_app_settings
from app.schemas.topology_builder import (
    AnalysisOut,
    BuilderRequest,
    CatalogOut,
    DeployJobInfo,
    DeployRequest,
    RequirementsOut,
    RouterImageOut,
    as_tuples,
)
from app.services.gns3_client import Gns3Error
from app.services.router_image import find_router_image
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


@router_topology_builder.get("/requirements")
async def requirements(service: TopologyDeployDep, settings: SettingsDep) -> RequirementsOut:
    """Plantillas que le faltan a GNS3 (p. ej. el c7200) y la imagen para crearla.

    Si GNS3 no responde, ``missing_templates`` es ``None``: la vista no
    bloquea nada por eso (el indicador de GNS3 ya lo avisa).
    """
    try:
        missing = await service.missing_templates()
    except Gns3Error:
        missing = None
    image = await asyncio.to_thread(find_router_image, settings.router_image_dir)
    return RequirementsOut(
        missing_templates=missing,
        router_image=RouterImageOut(filename=image.filename, size=image.size) if image else None,
    )


@router_topology_builder.get("/router-image")
async def router_image(settings: SettingsDep) -> FileResponse:
    """Descarga la imagen de IOS del c7200 para crear su plantilla en GNS3."""
    image = await asyncio.to_thread(find_router_image, settings.router_image_dir)
    if image is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Esta instalación no trae la imagen del router c7200.",
        )
    return FileResponse(image.path, media_type="application/octet-stream", filename=image.filename)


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
