"""Dobles de prueba compartidos: origen y destino de captura simulados."""

import asyncio
import struct
from collections.abc import AsyncGenerator, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from scapy.packet import Packet

from app.schemas.capture_index import CaptureIndex
from app.schemas.capture_request import Protocols
from app.services.gns3_client import Gns3Error

# Cabecera global de un PCAP vacío (little-endian, Ethernet).
PCAP_GLOBAL_HEADER = b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 1)

Raw = dict[str, Any]


class FakeTopologySource:
    """Simula el controlador de GNS3 con proyectos, nodos y enlaces en memoria."""

    def __init__(
        self,
        projects: list[Raw],
        nodes: dict[str, list[Raw]],
        links: dict[str, list[Raw]],
    ) -> None:
        self.projects = {project["project_id"]: dict(project) for project in projects}
        self.nodes = nodes
        self.links = links
        self.opened: list[str] = []
        self.calls: list[tuple[str, str]] = []
        self.version = "2.2.54"

    def _project(self, project_id: str) -> Raw:
        try:
            return self.projects[project_id]
        except KeyError:
            raise Gns3Error("GNS3 respondió 404: no existe", status_code=404) from None

    async def get_version(self) -> str:
        return self.version

    async def list_projects(self) -> list[Raw]:
        return list(self.projects.values())

    async def get_project(self, project_id: str) -> Raw:
        return self._project(project_id)

    async def open_project(self, project_id: str) -> Raw:
        project = self._project(project_id)
        project["status"] = "opened"
        self.opened.append(project_id)
        return project

    async def list_nodes(self, project_id: str) -> list[Raw]:
        return self.nodes[project_id]

    async def list_links(self, project_id: str) -> list[Raw]:
        return self.links[project_id]

    async def stop_nodes(self, project_id: str) -> None:
        self.calls.append(("stop_nodes", project_id))
        for node in self.nodes[project_id]:
            node["status"] = "stopped"

    async def close_project(self, project_id: str) -> None:
        self.calls.append(("close", project_id))
        self._project(project_id)["status"] = "closed"


class FakeTopology:
    """Servicio de topologías que acepta todo o falla con el error dado."""

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error

    async def ensure_capturable(self, project_id: object, link_id: object) -> None:
        if self._error is not None:
            raise self._error


SAMPLE_PROJECT_ID = str(uuid4())
SAMPLE_PC1, SAMPLE_PC2, SAMPLE_SWITCH = (str(uuid4()) for _ in range(3))
SAMPLE_LINK_A, SAMPLE_LINK_B = str(uuid4()), str(uuid4())


def _node(node_id: str, name: str, status: str = "started") -> Raw:
    ports = [
        {"adapter_number": 0, "port_number": n, "name": f"Ethernet{n}", "short_name": f"e{n}"}
        for n in range(2)
    ]
    return {"node_id": node_id, "name": name, "status": status, "ports": ports}


def _end(node_id: str, port: int = 0) -> Raw:
    return {"node_id": node_id, "adapter_number": 0, "port_number": port}


def build_sample_source(
    *, status: str = "opened", pc2_status: str = "started", capturing: bool = False
) -> FakeTopologySource:
    """Topología de ejemplo: PC1 y PC2 conectados a un switch SW1.

    Enlace A: PC1 e0 con SW1 e0 (`capturing` lo marca como capturando).
    Enlace B: PC2 e0 con SW1 e1 (`pc2_status` cambia el estado de PC2).
    """
    return FakeTopologySource(
        projects=[{"project_id": SAMPLE_PROJECT_ID, "name": "Lab", "status": status}],
        nodes={
            SAMPLE_PROJECT_ID: [
                _node(SAMPLE_PC1, "PC1"),
                _node(SAMPLE_PC2, "PC2", pc2_status),
                _node(SAMPLE_SWITCH, "SW1"),
            ]
        },
        links={
            SAMPLE_PROJECT_ID: [
                {"link_id": SAMPLE_LINK_A, "capturing": capturing,
                 "nodes": [_end(SAMPLE_PC1), _end(SAMPLE_SWITCH, 0)]},
                {"link_id": SAMPLE_LINK_B, "capturing": False,
                 "nodes": [_end(SAMPLE_PC2), _end(SAMPLE_SWITCH, 1)]},
            ]
        },
    )

class FakeSource:
    """Simula la API de GNS3 con fragmentos de PCAP predefinidos."""

    def __init__(
        self,
        chunks: list[bytes],
        *,
        hang: bool = False,
        fail_start: bool = False,
    ) -> None:
        self._chunks = chunks
        self._hang = hang
        self._fail_start = fail_start
        self.calls: list[str] = []

    async def start_capture(self, project_id: str, link_id: str) -> None:
        self.calls.append("start")
        if self._fail_start:
            raise Gns3Error("GNS3 respondió 409: enlace ocupado")

    async def stop_capture(self, project_id: str, link_id: str) -> None:
        self.calls.append("stop")

    async def stream_pcap(
        self, project_id: str, link_id: str
    ) -> AsyncGenerator[bytes, None]:
        for chunk in self._chunks:
            yield chunk
            await asyncio.sleep(0)
        if self._hang:
            await asyncio.Event().wait()  # Enlace sin más tráfico.


class FakeSink:
    """Registra cuántos paquetes se guardaron en cada llamada."""

    def __init__(self) -> None:
        self.saved: list[int] = []

    async def save(
        self,
        *,
        session_id: UUID,
        protocol: Protocols,
        packets: Sequence[Packet],
        captured_at: datetime,
    ) -> CaptureIndex | None:
        self.saved.append(len(packets))
        return CaptureIndex(
            filename="captura.pcap",
            filepath="/tmp/captura.pcap",
            protocol=protocol,
            packet_count=len(packets),
            captured_at=captured_at,
        )
