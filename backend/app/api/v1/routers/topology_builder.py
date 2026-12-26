"""Endpoints del constructor de topologías.

Endpoints:
    - ``POST /parse``: analiza el texto de una topología y devuelve los
      equipos, enlaces, segmentos, posiciones, configuraciones y problemas.
    - ``GET  /catalog``: equipos que se pueden declarar y sus puertos.

Analizar no toca GNS3: se puede llamar en cada pausa al escribir. Las
funciones son síncronas (cálculo puro), así que FastAPI las corre en su
grupo de hilos sin bloquear el resto de la API.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import AppSettings, get_app_settings
from app.schemas.topology_builder import AnalysisOut, BuilderRequest, CatalogOut
from app.services.topology_builder import analyze

router_topology_builder = APIRouter(
    prefix="/api/topology-builder", tags=["Constructor de topologías"]
)

SettingsDep = Annotated[AppSettings, Depends(get_app_settings)]


@router_topology_builder.post("/parse")
def parse_topology(request: BuilderRequest, settings: SettingsDep) -> AnalysisOut:
    """Analiza una topología escrita en el lenguaje descriptivo."""
    return AnalysisOut.of(analyze(request.text, settings.topology_max_routers))


@router_topology_builder.get("/catalog")
def catalog(settings: SettingsDep) -> CatalogOut:
    """Equipos que admite el lenguaje (los instalados en GNS3) y sus límites."""
    return CatalogOut.build(settings.topology_max_routers)
