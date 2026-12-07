"""Pruebas del gestor de sesiones de captura."""

import asyncio
from uuid import UUID, uuid4

import pytest

from app.schemas.capture_request import CaptureRequest, Protocols
from app.services.capture_manager import CaptureManager, LinkBusyError
from app.services.capture_session import TERMINAL_EVENTS, CaptureSession, CaptureStatus
from tests.fakes import PCAP_GLOBAL_HEADER, FakeSink, FakeSource

pytestmark = pytest.mark.anyio

TIMEOUT = 5.0
PROJECT_ID = uuid4()


def _request(link_id: UUID | None = None) -> CaptureRequest:
    return CaptureRequest(
        project_id=PROJECT_ID,
        link_id=link_id or uuid4(),
        packets=5,
        protocol=Protocols.ICMP,
    )


def _manager(max_finished: int = 20) -> CaptureManager:
    # El enlace queda abierto sin tráfico: la sesión sigue activa hasta
    # que alguien pida detenerla.
    source = FakeSource([PCAP_GLOBAL_HEADER], hang=True)
    return CaptureManager(source, FakeSink(), max_finished)


async def _finish(manager: CaptureManager, session: CaptureSession) -> None:
    """Detiene la sesión y espera su evento final."""
    manager.stop(session.id)
    async with asyncio.timeout(TIMEOUT):
        while (await session.events.get()).name not in TERMINAL_EVENTS:
            pass


async def test_start_registers_and_runs_session() -> None:
    manager = _manager()
    session = manager.start(_request())

    assert manager.get(session.id) is session
    assert session.is_active

    await _finish(manager, session)
    assert session.status is CaptureStatus.FINISHED


async def test_rejects_second_capture_on_same_link() -> None:
    manager = _manager()
    link_id = uuid4()
    first = manager.start(_request(link_id))

    with pytest.raises(LinkBusyError):
        manager.start(_request(link_id))

    other = manager.start(_request(uuid4()))  # Otro enlace: permitido.
    await _finish(manager, first)
    await _finish(manager, other)


async def test_link_is_free_after_session_finishes() -> None:
    manager = _manager()
    link_id = uuid4()
    first = manager.start(_request(link_id))
    await _finish(manager, first)

    second = manager.start(_request(link_id))
    await _finish(manager, second)


async def test_stop_unknown_session_returns_false() -> None:
    assert _manager().stop(uuid4()) is False


async def test_evicts_oldest_finished_sessions() -> None:
    manager = _manager(max_finished=1)
    first = manager.start(_request())
    await _finish(manager, first)
    second = manager.start(_request())
    await _finish(manager, second)

    third = manager.start(_request())  # Ahora hay 2 terminadas: sobra la 1.ª.

    assert manager.get(first.id) is None
    assert manager.get(second.id) is second
    await _finish(manager, third)


async def test_shutdown_stops_active_sessions() -> None:
    manager = _manager()
    session = manager.start(_request())

    async with asyncio.timeout(TIMEOUT):
        await manager.shutdown()

    assert session.status is CaptureStatus.FINISHED
