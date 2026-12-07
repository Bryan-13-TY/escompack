"""Esquemas de las respuestas de la API de captura."""

from uuid import UUID

from pydantic import BaseModel, Field


class CaptureStarted(BaseModel):
    """Respuesta al iniciar una captura."""

    session_id: UUID


class CaptureSessionStatus(BaseModel):
    """Estado actual de una sesión de captura."""

    session_id: UUID
    status: str
    packet_count: int = Field(ge=0)
