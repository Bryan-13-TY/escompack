"""Endpoints de manipulación de capturas guardadas.

Los paquetes se numeran desde 1, como en la tabla de la interfaz.

Endpoints:
    - ``GET  /captures/{id}/packets``: página de la lista de paquetes.
    - ``GET  /captures/{id}/packets/{n}``: un paquete por capas.
    - ``POST /captures/{id}/packets/{n}/preview``: prueba de cambios.
    - ``POST /captures/{id}/save``: crea el PCAP derivado.
    - ``GET  /captures/{id}/download``: descarga el archivo PCAP.
    - ``DELETE /captures/{id}``: borra la captura (documento y archivo).
"""

from fastapi import APIRouter, Query, status
from fastapi.responses import FileResponse

from app.api.v1.dependencies import ManipulationDep
from app.schemas.manipulation import (
    DeletedCaptureResponse,
    DerivedCaptureResponse,
    PacketDetail,
    PacketPage,
    PreviewRequest,
    SaveRequest,
)
from app.services.packet_editor import PreviewResult

router_manipulation = APIRouter(prefix="/api/manipulation", tags=["Manipulación"])

PAGE_SIZE = 20
# Tipo MIME registrado para los archivos de libpcap
PCAP_MEDIA_TYPE = "application/vnd.tcpdump.pcap"


@router_manipulation.get("/captures/{capture_id}/packets")
async def list_packets(
    capture_id: str,
    service: ManipulationDep,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=PAGE_SIZE, ge=1, le=100),
) -> PacketPage:
    """Página de la tabla de paquetes de una captura."""
    return await service.page(capture_id, offset, limit)


@router_manipulation.get("/captures/{capture_id}/packets/{number}")
async def get_packet(
    capture_id: str, number: int, service: ManipulationDep
) -> PacketDetail:
    """Un paquete representado por sus cuatro capas."""
    return await service.detail(capture_id, number)


@router_manipulation.post("/captures/{capture_id}/packets/{number}/preview")
async def preview_packet(
    capture_id: str, number: int, data: PreviewRequest, service: ManipulationDep
) -> PreviewResult:
    """Prueba cambios sobre un paquete sin guardar nada.

    Responde 200 aunque los cambios sean inválidos: ``valid`` indica si se
    pudo construir el paquete y ``issues`` explica por qué no.
    """
    return await service.preview(capture_id, number, data.changes)


@router_manipulation.post(
    "/captures/{capture_id}/save", status_code=status.HTTP_201_CREATED
)
async def save_capture(
    capture_id: str, data: SaveRequest, service: ManipulationDep
) -> DerivedCaptureResponse:
    """Crea un PCAP derivado con los cambios; la captura original no cambia."""
    return await service.save(capture_id, data.edits)


@router_manipulation.get(
    "/captures/{capture_id}/download",
    response_class=FileResponse,
    responses={200: {"content": {PCAP_MEDIA_TYPE: {}}}},
)
async def download_capture(capture_id: str, service: ManipulationDep) -> FileResponse:
    """Descarga el archivo PCAP de la captura, byte por byte como está guardado.

    ``Content-Disposition: attachment`` hace que el navegador lo guarde con
    el nombre de la captura en lugar de mostrarlo.
    """
    capture = await service.file(capture_id)
    return FileResponse(
        capture.path, media_type=PCAP_MEDIA_TYPE, filename=capture.filename
    )


@router_manipulation.delete("/captures/{capture_id}")
async def delete_capture(capture_id: str, service: ManipulationDep) -> DeletedCaptureResponse:
    """Borra la captura: su documento en MongoDB y su archivo PCAP.

    Las capturas derivadas de ella se conservan y dejan de apuntar a la
    original. Responde 404 si la captura no existe.
    """
    return await service.delete(capture_id)
