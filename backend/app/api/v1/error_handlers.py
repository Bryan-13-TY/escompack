"""Traducción de errores de dominio a respuestas HTTP."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.services.gns3_client import Gns3Error
from app.services.manipulation import (
    CaptureFileError,
    CaptureNotFoundError,
    EditRejectedError,
    ManipulationError,
    NothingToSaveError,
    PacketNotFoundError,
)
from app.services.packet_analysis import UnsupportedLinkTypeError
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


_STATUS_BY_MANIPULATION_ERROR: dict[type[ManipulationError], int] = {
    CaptureNotFoundError: status.HTTP_404_NOT_FOUND,
    PacketNotFoundError: status.HTTP_404_NOT_FOUND,
    EditRejectedError: 422,
    NothingToSaveError: 422,
    CaptureFileError: status.HTTP_500_INTERNAL_SERVER_ERROR,
}


def register_error_handlers(app: FastAPI) -> None:
    """Registra los manejadores de errores de dominio.

    Cubre `TopologyError`, `Gns3Error`, `ManipulationError` y
    `UnsupportedLinkTypeError`.

    Ambos responden con `{"detail": "<mensaje>"}`, el mismo formato que
    `HTTPException`, para que el frontend los trate igual.
    """

    @app.exception_handler(TopologyError)
    async def handle_topology_error(
        _request: Request, error: TopologyError
    ) -> JSONResponse:
        code = _STATUS_BY_ERROR.get(type(error), status.HTTP_400_BAD_REQUEST)
        return JSONResponse({"detail": str(error)}, status_code=code)

    @app.exception_handler(ManipulationError)
    async def handle_manipulation_error(
        _request: Request, error: ManipulationError
    ) -> JSONResponse:
        code = _STATUS_BY_MANIPULATION_ERROR.get(
            type(error), status.HTTP_400_BAD_REQUEST
        )
        body: dict[str, object] = {"detail": str(error)}
        if isinstance(error, EditRejectedError):
            # Errores por paquete, para marcarlos en la interfaz.
            body["packets"] = {
                str(number): [issue.model_dump(mode="json") for issue in issues]
                for number, issues in error.issues.items()
            }
        return JSONResponse(body, status_code=code)

    @app.exception_handler(UnsupportedLinkTypeError)
    async def handle_unsupported_link(
        _request: Request, error: UnsupportedLinkTypeError
    ) -> JSONResponse:
        return JSONResponse(
            {"detail": str(error)}, status_code=422
        )

    @app.exception_handler(Gns3Error)
    async def handle_gns3_error(_request: Request, error: Gns3Error) -> JSONResponse:
        logger.warning("Fallo al hablar con GNS3: %s", error)
        return JSONResponse(
            {"detail": GNS3_UNAVAILABLE}, status_code=status.HTTP_502_BAD_GATEWAY
        )
