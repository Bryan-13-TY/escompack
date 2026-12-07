"""Pruebas de CaptureSession con una fuente y un destino simulados."""

import asyncio
from collections.abc import Callable
from uuid import uuid4

import pytest
from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Packet

from app.schemas import CaptureRequest, Protocols
from app.services import (
    CaptureSession,
    CaptureStatus,
    EventName,
    SessionEvent,
)
from tests.fakes import FakeSink, FakeSource

pytestmark = pytest.mark.anyio

TIMEOUT = 5.0
PROJECT_ID = uuid4()
LINK_ID = uuid4()


def _request(protocol: Protocols = Protocols.ICMP, packets: int = 5) -> CaptureRequest:
    return CaptureRequest(
        project_id=PROJECT_ID, link_id=LINK_ID, packets=packets, protocol=protocol
    )


def _icmp(seq: int) -> Packet:
    return Ether() / IP(src="10.0.0.1", dst="10.0.0.2") / ICMP(seq=seq)


def _arp() -> Packet:
    return Ether() / ARP(psrc="10.0.0.1", pdst="10.0.0.2")


def _drain(queue: asyncio.Queue[SessionEvent]) -> list[SessionEvent]:
    events: list[SessionEvent] = []
    while not queue.empty():
        events.append(queue.get_nowait())
    return events


async def test_stops_at_requested_count_and_filters_by_protocol(
    build_pcap: Callable[[list[Packet]], bytes],
) -> None:
    packets = [_icmp(0), _arp(), _icmp(1), _arp(), _icmp(2), _icmp(3), _icmp(4), _icmp(5)]
    source, sink = FakeSource([build_pcap(packets)]), FakeSink()
    session = CaptureSession(_request(packets=5), source, sink)

    async with asyncio.timeout(TIMEOUT):
        await session.run()

    events = _drain(session.events)
    assert [e.name for e in events] == [EventName.PACKET] * 5 + [
        EventName.CAPTURE_FINISHED
    ]
    assert [e.data["number"] for e in events[:5]] == [1, 2, 3, 4, 5]
    assert {e.data["protocol"] for e in events[:5]} == {"icmp"}
    assert events[-1].data["packet_count"] == 5
    assert session.status is CaptureStatus.FINISHED
    assert source.calls == ["start", "stop"]
    assert sink.saved == [5]


async def test_stop_request_interrupts_idle_stream(
    build_pcap: Callable[[list[Packet]], bytes],
) -> None:
    source = FakeSource([build_pcap([_icmp(0), _icmp(1)])], hang=True)
    sink = FakeSink()
    session = CaptureSession(_request(), source, sink)
    task = asyncio.create_task(session.run())

    async with asyncio.timeout(TIMEOUT):
        for _ in range(2):
            await session.events.get()
        session.request_stop()
        await task

    events = _drain(session.events)
    assert [e.name for e in events] == [EventName.CAPTURE_FINISHED]
    assert events[0].data["packet_count"] == 2
    assert sink.saved == [2]
    assert source.calls == ["start", "stop"]


async def test_stream_end_without_matches_finishes_without_saving(
    build_pcap: Callable[[list[Packet]], bytes],
) -> None:
    source, sink = FakeSource([build_pcap([_icmp(0), _arp()])]), FakeSink()
    session = CaptureSession(_request(Protocols.TCP), source, sink)

    async with asyncio.timeout(TIMEOUT):
        await session.run()

    events = _drain(session.events)
    assert [e.name for e in events] == [EventName.CAPTURE_FINISHED]
    assert events[0].data == {
        "session_id": str(session.id),
        "packet_count": 0,
        "filename": None,
    }
    assert sink.saved == []


async def test_start_failure_publishes_error() -> None:
    source, sink = FakeSource([], fail_start=True), FakeSink()
    session = CaptureSession(_request(), source, sink)

    async with asyncio.timeout(TIMEOUT):
        await session.run()

    events = _drain(session.events)
    assert [e.name for e in events] == [EventName.CAPTURE_ERROR]
    assert "409" in events[0].data["message"]
    assert session.status is CaptureStatus.FAILED
    assert source.calls == ["start"]
    assert sink.saved == []


async def test_corrupt_stream_still_stops_the_capture() -> None:
    source, sink = FakeSource([b"\x00" * 24]), FakeSink()
    session = CaptureSession(_request(), source, sink)

    async with asyncio.timeout(TIMEOUT):
        await session.run()

    events = _drain(session.events)
    assert [e.name for e in events] == [EventName.CAPTURE_ERROR]
    assert session.status is CaptureStatus.FAILED
    assert source.calls == ["start", "stop"]
    assert sink.saved == []
