"""Traducción de errores de dominio a respuestas HTTP."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.services.gns3_client import Gns3Error
from app.services.topology import (
    LinkCapturingError,
    LinkNotFoundError,
    NodesNotStartedError,
    ProjectClosedError,
    ProjectNotFoundError,
    TopologyError,
)

logger = logging.getLogger(__name__)

GNS3_UNAVAILABLE = "No se pudo comunicar con GNS3. Comprueba que esté abierto."

_STATUS_BY_ERROR: dict[type[TopologyError], int] = {
    ProjectNotFoundError: status.HTTP_404_NOT_FOUND,
    LinkNotFoundError: status.HTTP_404_NOT_FOUND,
    ProjectClosedError: status.HTTP_409_CONFLICT,
    NodesNotStartedError: status.HTTP_409_CONFLICT,
    LinkCapturingError: status.HTTP_409_CONFLICT,
}


def register_error_handlers(app: FastAPI) -> None:
    """Registra los manejadores de `TopologyError` y `Gns3Error`.

    Ambos responden con `{"detail": "<mensaje>"}`, el mismo formato que
    `HTTPException`, para que el frontend los trate igual.
    """

    @app.exception_handler(TopologyError)
    async def handle_topology_error(
        _request: Request, error: TopologyError
    ) -> JSONResponse:
        code = _STATUS_BY_ERROR.get(type(error), status.HTTP_400_BAD_REQUEST)
        return JSONResponse({"detail": str(error)}, status_code=code)

    @app.exception_handler(Gns3Error)
    async def handle_gns3_error(_request: Request, error: Gns3Error) -> JSONResponse:
        logger.warning("Fallo al hablar con GNS3: %s", error)
        return JSONResponse(
            {"detail": GNS3_UNAVAILABLE}, status_code=status.HTTP_502_BAD_GATEWAY
        )
