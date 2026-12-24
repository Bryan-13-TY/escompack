"""Endpoints del reenvío de paquetes a GNS3.

Endpoints:
    - ``GET  /projects/{id}/targets``: nodos y puertos que pueden recibir.
    - ``POST /jobs``: valida y lanza un reenvío (responde 202).
    - ``GET  /jobs/current``: el reenvío en curso, o ``null``.
    - ``GET  /jobs/{id}``: avance de un reenvío.
    - ``POST /jobs/{id}/cancel``: lo detiene y borra el Cloud temporal.
    - ``GET  /injector``: si el inyector está en ejecución.
"""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.v1.dependencies import ForwardingDep, InjectorDep
from app.schemas.forwarding import ForwardJobInfo, ForwardRequest, TargetNode

router_forwarding = APIRouter(prefix="/api/forwarding", tags=["Reenvío"])


@router_forwarding.get("/projects/{project_id}/targets")
async def list_targets(project_id: UUID, service: ForwardingDep) -> list[TargetNode]:
    """Nodos de un proyecto abierto con sus puertos Ethernet (libres u ocupados)."""
    return await service.targets(project_id)


@router_forwarding.get("/injector")
async def injector_status(injector: InjectorDep) -> dict[str, bool]:
    """Comprueba el inyector; si no responde, contesta 503 con el motivo."""
    await injector.ping()
    return {"running": True}


@router_forwarding.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
async def start_job(request: ForwardRequest, service: ForwardingDep) -> ForwardJobInfo:
    """Lanza un reenvío; su avance se consulta con ``GET /jobs/{id}``."""
    return await service.start(request)


@router_forwarding.get("/jobs/current")
async def current_job(service: ForwardingDep) -> ForwardJobInfo | None:
    """El reenvío en curso (p. ej. tras recargar la página), o ``null``."""
    return service.current()


@router_forwarding.get("/jobs/{job_id}")
async def get_job(job_id: str, service: ForwardingDep) -> ForwardJobInfo:
    """Estado y avance de un reenvío."""
    return service.job(job_id)


@router_forwarding.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, service: ForwardingDep) -> ForwardJobInfo:
    """Detiene el reenvío y espera a que se borre el Cloud temporal."""
    return await service.cancel(job_id)
