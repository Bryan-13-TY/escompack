"""Endpoints de la captura de tráfico en enlaces de GNS3."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.v1.dependencies import TopologyDep
from app.schemas.capture_request import CaptureRequest
from app.schemas.capture_response import CaptureSessionStatus, CaptureStarted
from app.services.capture_manager import CaptureManager, LinkBusyError
from app.services.capture_session import (
    TERMINAL_EVENTS,
    CaptureSession,
    SessionEvent,
)

router_capture = APIRouter(prefix="/api/capture", tags=["Captura"])

HEARTBEAT_SECONDS = 15.0
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def get_capture_manager(request: Request) -> CaptureManager:
    """Dependencia: el gestor creado al arrancar la aplicación."""
    return request.app.state.capture_manager


ManagerDep = Annotated[CaptureManager, Depends(get_capture_manager)]


def _get_session_or_404(manager: CaptureManager, session_id: UUID) -> CaptureSession:
    session = manager.get(session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La captura no existe.")
    return session


def format_sse(event: SessionEvent) -> str:
    """Serializa un evento en el formato de Server-Sent Events."""
    payload = json.dumps(event.data, ensure_ascii=False)
    return f"event: {event.name}\ndata: {payload}\n\n"


async def _event_stream(session: CaptureSession) -> AsyncIterator[str]:
    """Entrega los eventos de la sesión hasta que termina.

    Si el cliente se desconecta antes del evento final, se detiene la
    captura para no dejarla corriendo sin nadie que la reciba.
    """
    finished = False
    try:
        while True:
            try:
                event = await asyncio.wait_for(
                    session.events.get(), timeout=HEARTBEAT_SECONDS
                )
            except TimeoutError:
                yield ": keep-alive\n\n"  # Comentario SSE: mantiene la conexión.
                continue
            yield format_sse(event)
            if event.name in TERMINAL_EVENTS:
                finished = True
                return
    finally:
        if not finished:
            session.request_stop()


@router_capture.post("/start", status_code=status.HTTP_201_CREATED)
async def start_capture(
    data: CaptureRequest, manager: ManagerDep, topology: TopologyDep
) -> CaptureStarted:
    """Inicia una captura en un enlace de GNS3 y devuelve su identificador.

    Antes de iniciar se comprueba que el proyecto esté abierto, que los
    nodos del enlace estén iniciados y que el enlace no esté capturando.
    Esos fallos se responden como 404 o 409 (ver `error_handlers`).
    Los errores posteriores al inicio llegan por el flujo con `capture_error`.
    """
    await topology.ensure_capturable(data.project_id, data.link_id)
    try:
        session = manager.start(data)
    except LinkBusyError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return CaptureStarted(session_id=session.id)


@router_capture.post("/{session_id}/stop", status_code=status.HTTP_202_ACCEPTED)
async def stop_capture(session_id: UUID, manager: ManagerDep) -> dict[str, str]:
    """Pide detener una captura; el cierre llega por el flujo."""
    if not manager.stop(session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La captura no existe.")
    return {"status": "stopping"}


@router_capture.get("/{session_id}/status")
async def capture_status(
    session_id: UUID, manager: ManagerDep
) -> CaptureSessionStatus:
    """Devuelve el estado de una captura."""
    session = _get_session_or_404(manager, session_id)
    return CaptureSessionStatus(
        session_id=session.id,
        status=session.status.value,
        packet_count=session.packet_count,
    )


@router_capture.get("/{session_id}/stream")
async def stream_capture(session_id: UUID, manager: ManagerDep) -> StreamingResponse:
    """Flujo SSE con los paquetes y el evento final de la captura."""
    session = _get_session_or_404(manager, session_id)
    return StreamingResponse(
        _event_stream(session),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )
