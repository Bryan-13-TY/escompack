"""Gestor de sesiones de captura activas y recientes."""

import asyncio
from uuid import UUID

from app.schemas.capture_request import CaptureRequest
from app.services.capture_session import CaptureSession, CaptureSink, CaptureSource

DEFAULT_MAX_FINISHED = 20
SHUTDOWN_GRACE_SECONDS = 5.0


class LinkBusyError(Exception):
    """Ya existe una captura activa en el enlace solicitado."""


class CaptureManager:
    """Crea, registra y detiene sesiones de captura.

    Debe usarse dentro del bucle de eventos de asyncio: `start` lanza
    una tarea en segundo plano.
    """

    def __init__(
        self,
        source: CaptureSource,
        sink: CaptureSink,
        max_finished: int = DEFAULT_MAX_FINISHED,
    ) -> None:
        self._source = source
        self._sink = sink
        self._max_finished = max_finished
        self._sessions: dict[UUID, CaptureSession] = {}
        self._tasks: dict[UUID, asyncio.Task[None]] = {}

    def start(self, request: CaptureRequest) -> CaptureSession:
        """Registra una sesión nueva y la ejecuta en segundo plano.

        Raises:
            LinkBusyError: Si el enlace ya tiene una captura activa.
        """
        link_key = (request.project_id, request.link_id)
        if any(
            session.is_active and session.link_key == link_key
            for session in self._sessions.values()
        ):
            raise LinkBusyError("Ya hay una captura activa en este enlace.")

        session = CaptureSession(request, self._source, self._sink)
        self._sessions[session.id] = session
        task = asyncio.create_task(session.run(), name=f"capture-{session.id}")
        self._tasks[session.id] = task
        task.add_done_callback(lambda _: self._tasks.pop(session.id, None))
        self._evict_finished()
        return session

    def get(self, session_id: UUID) -> CaptureSession | None:
        """Devuelve la sesión con ese identificador, si existe."""
        return self._sessions.get(session_id)

    def stop(self, session_id: UUID) -> bool:
        """Pide detener una sesión; devuelve `False` si no existe."""
        session = self._sessions.get(session_id)
        if session is None:
            return False
        session.request_stop()
        return True

    async def shutdown(self) -> None:
        """Detiene las sesiones activas al apagar la aplicación."""
        for session in self._sessions.values():
            if session.is_active:
                session.request_stop()
        tasks = list(self._tasks.values())
        if not tasks:
            return
        _, pending = await asyncio.wait(tasks, timeout=SHUTDOWN_GRACE_SECONDS)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)

    def _evict_finished(self) -> None:
        """Descarta las sesiones terminadas más antiguas."""
        finished = [
            session_id
            for session_id, session in self._sessions.items()
            if not session.is_active
        ]
        excess = max(0, len(finished) - self._max_finished)
        for session_id in finished[:excess]:
            del self._sessions[session_id]
