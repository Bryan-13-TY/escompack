"""Reenvío de los paquetes de una captura a una topología de GNS3.

Camino de las tramas::

    backend (Docker) ──TCP──▶ inyector (WSL) ──UDP──▶ Cloud temporal ──enlace──▶ nodo

1. Se valida todo lo que se puede antes de responder: captura Ethernet,
   selección de paquetes, proyecto abierto, nodo iniciado, puerto libre e
   inyector en ejecución.
2. En segundo plano se crea un nodo **Cloud temporal** en el servidor de
   GNS3 de Windows (``local``) con un *túnel UDP*: uBridge entrega al enlace
   cada datagrama que llega a ``cloud_port`` desde exactamente
   ``tunnel_host:source_port``. Se enlaza con el puerto elegido y se arranca.
3. Las tramas pasan al inyector, que las manda por UDP desde
   ``source_port``. El ritmo se planifica contra un reloj monótono
   (desfase acumulado cero: cada trama tiene su instante absoluto).
4. Pase lo que pase, al final se borra el Cloud (GNS3 borra su enlace).

Solo hay un reenvío a la vez: los puertos del túnel son fijos.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from app.schemas.forwarding import (
    ForwardJobInfo,
    ForwardRequest,
    JobState,
    TargetNode,
    TargetPort,
    TimingMode,
)

from .gns3_client import Gns3Error
from .injector_client import InjectorError
from .manipulation import CapturePackets
from .pcap_stream import RawPacket
from .topology import PROJECT_OPENED, ProjectClosedError, ProjectNotFoundError

logger = logging.getLogger(__name__)

#: Nombre del Cloud temporal; también sirve para borrar los que queden de
#: un reenvío interrumpido (p. ej. si se reinició el backend a la mitad).
TEMP_CLOUD_NAME = "ESCOMPack-reenvio"
ETHERNET_LINK_TYPE = 1
NODE_STARTED = "started"
#: Nodos que no tienen sentido como destino (otro Cloud o un NAT).
EXCLUDED_NODE_TYPES = frozenset({"cloud", "nat"})
NS_PER_SECOND = 1_000_000_000
#: Reenvíos terminados que se recuerdan para consultarlos.
MAX_KEPT_JOBS = 20

Raw = dict[str, Any]


class ForwardingError(Exception):
    """Error del reenvío con un mensaje para el usuario."""


class InvalidSelectionError(ForwardingError):
    """La selección de paquetes no se entiende o pide paquetes que no existen."""


class UnsupportedCaptureError(ForwardingError):
    """La captura no es de Ethernet: no se puede meter en un enlace de GNS3."""


class TargetNotFoundError(ForwardingError):
    """El nodo o el puerto de destino no existen."""


class TargetUnavailableError(ForwardingError):
    """El destino existe pero no puede recibir (nodo detenido, puerto ocupado)."""


class ForwardingBusyError(ForwardingError):
    """Ya hay un reenvío en curso."""


class JobNotFoundError(ForwardingError):
    """No hay un reenvío con ese identificador."""


class ForwardingGns3(Protocol):
    """Lo que el reenvío usa de :class:`~.gns3_client.Gns3Client`."""

    async def get_project(self, project_id: str) -> Raw: ...
    async def list_nodes(self, project_id: str) -> list[Raw]: ...
    async def list_links(self, project_id: str) -> list[Raw]: ...
    async def create_node(self, project_id: str, node: Raw) -> Raw: ...
    async def start_node(self, project_id: str, node_id: str) -> None: ...
    async def delete_node(self, project_id: str, node_id: str) -> None: ...
    async def create_link(self, project_id: str, endpoints: list[Raw]) -> Raw: ...


class PacketSource(Protocol):
    """Lo que el reenvío usa de :class:`~.manipulation.ManipulationService`."""

    async def packets(self, capture_id: str) -> CapturePackets: ...


class FrameSession(Protocol):
    """Un envío abierto con el inyector."""

    async def send(self, frame: bytes) -> None: ...


class Injector(Protocol):
    """Lo que el reenvío usa de :class:`~.injector_client.InjectorClient`."""

    async def ping(self) -> None: ...

    def session(
        self, target_host: str, target_port: int, source_port: int
    ) -> AbstractAsyncContextManager[FrameSession]: ...


@dataclass(frozen=True, slots=True)
class ForwardingSettings:
    """Cómo se arma el túnel entre el inyector y el Cloud temporal.

    :ivar compute_id: Servidor de GNS3 donde se crea el Cloud.
    :ivar tunnel_host: Dirección del túnel, vista por el Cloud y el inyector.
    :ivar cloud_port: Puerto UDP donde escucha el Cloud (``lport``).
    :ivar source_port: Puerto UDP desde el que manda el inyector (``rport``).
    :ivar settle_seconds: Espera tras arrancar el Cloud.
    """

    compute_id: str = "local"
    tunnel_host: str = "127.0.0.1"
    cloud_port: int = 20500
    source_port: int = 31500
    settle_seconds: float = 1.0


def parse_selection(text: str | None, total: int) -> list[int]:
    """Convierte una selección como ``"1-3, 7"`` en números de paquete.

    Acepta números y rangos ``a-b`` separados por comas o espacios. El
    resultado va en orden y sin repetidos (los paquetes salen en el orden
    de la captura). Vacío o ``None`` es toda la captura.

    :param text: Lo que escribió el usuario.
    :param total: Paquetes de la captura (se numeran desde 1).
    :returns: Números de paquete, de menor a mayor.
    :raises InvalidSelectionError: Si un trozo no es número ni rango, un
        rango está al revés o un paquete no existe.
    """
    if text is None or not text.strip():
        if total == 0:
            raise InvalidSelectionError("La captura no tiene paquetes.")
        return list(range(1, total + 1))

    chosen: set[int] = set()
    for piece in text.replace(",", " ").split():
        start_text, dash, end_text = piece.partition("-")
        if not start_text.isdigit() or (dash and not end_text.isdigit()):
            raise InvalidSelectionError(
                f"«{piece}» no es un número de paquete ni un rango como «1-3»."
            )
        start = int(start_text)
        end = int(end_text) if dash else start
        if start > end:
            raise InvalidSelectionError(
                f"El rango «{piece}» está al revés; escríbelo como «{end}-{start}»."
            )
        if start < 1 or end > total:
            raise InvalidSelectionError(
                f"La captura tiene {total} paquetes; «{piece}» se sale de ese rango."
            )
        chosen.update(range(start, end + 1))
    return sorted(chosen)


def schedule(
    packets: Sequence[RawPacket], timing: TimingMode, interval_ms: int
) -> list[float]:
    """Instante de envío de cada paquete, en segundos desde el primero.

    Con ``original`` se repiten las pausas de la captura entre los paquetes
    elegidos (si el reloj de la captura retrocede, la pausa es 0). Con
    ``interval``, la pausa es fija.
    """
    if timing is TimingMode.INTERVAL:
        return [index * interval_ms / 1000 for index in range(len(packets))]
    offsets: list[float] = []
    elapsed = 0.0
    previous: int | None = None
    for packet in packets:
        if previous is not None:
            elapsed += max(0, packet.timestamp_ns - previous) / NS_PER_SECOND
        offsets.append(elapsed)
        previous = packet.timestamp_ns
    return offsets


def port_name(port: Raw) -> str:
    """Nombre visible de un puerto de GNS3."""
    return port.get("name") or port.get("short_name") or (
        f"{port['adapter_number']}/{port['port_number']}"
    )


def _used_ports(links: list[Raw]) -> set[tuple[str, int, int]]:
    return {
        (end["node_id"], end["adapter_number"], end["port_number"])
        for link in links
        for end in link["nodes"]
    }


def _ethernet_ports(node: Raw, used: set[tuple[str, int, int]]) -> list[TargetPort]:
    return [
        TargetPort(
            adapter_number=port["adapter_number"],
            port_number=port["port_number"],
            name=port_name(port),
            free=(node["node_id"], port["adapter_number"], port["port_number"]) not in used,
        )
        for port in node.get("ports") or []
        if port.get("link_type", "ethernet") == "ethernet"
    ]


def _is_temporary(node: Raw) -> bool:
    return node.get("node_type") == "cloud" and node["name"].startswith(TEMP_CLOUD_NAME)


@dataclass(slots=True)
class _Job:
    """Reenvío en curso o terminado; :meth:`info` lo expone a la API."""

    capture_id: str
    filename: str
    target: str
    total: int
    estimated_seconds: float
    created_at: datetime
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: JobState = JobState.PREPARING
    sent: int = 0
    error: str | None = None
    warning: str | None = None
    finished_at: datetime | None = None
    task: asyncio.Task[None] | None = None
    cancel_requested: bool = False
    cleaning_up: bool = False

    def info(self) -> ForwardJobInfo:
        return ForwardJobInfo(
            job_id=self.job_id,
            capture_id=self.capture_id,
            filename=self.filename,
            target=self.target,
            state=self.state,
            total=self.total,
            sent=self.sent,
            estimated_seconds=self.estimated_seconds,
            error=self.error,
            warning=self.warning,
            created_at=self.created_at,
            finished_at=self.finished_at,
        )


@dataclass(frozen=True, slots=True)
class _Plan:
    """Todo lo validado que necesita el envío en segundo plano."""

    project_id: str
    target_node: Raw
    adapter_number: int
    port_number: int
    frames: list[bytes]
    offsets: list[float]


class ForwardingService:
    """Valida, lanza, sigue y cancela reenvíos.

    :param gns3: Cliente de GNS3.
    :param packets: De dónde salen los paquetes de las capturas.
    :param injector: Cliente del inyector.
    :param settings: Puertos y servidor del túnel.
    :param sleep: Espera asíncrona (se sustituye en las pruebas).
    :param clock: Reloj monótono, en segundos.
    :param now: Fecha y hora actuales, para los registros.
    """

    def __init__(
        self,
        gns3: ForwardingGns3,
        packets: PacketSource,
        injector: Injector,
        settings: ForwardingSettings | None = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._gns3 = gns3
        self._packets = packets
        self._injector = injector
        self._settings = settings or ForwardingSettings()
        self._sleep = sleep
        self._clock = clock
        self._now = now
        self._jobs: dict[str, _Job] = {}
        self._start_lock = asyncio.Lock()

    # --- Consultas ----------------------------------------------------

    async def targets(self, project_id: UUID) -> list[TargetNode]:
        """Nodos del proyecto que pueden recibir, con sus puertos Ethernet.

        Se omiten los Cloud y NAT (incluidos los temporales del reenvío) y
        los nodos sin puertos Ethernet.

        :raises ProjectNotFoundError: Si el proyecto no existe.
        :raises ProjectClosedError: Si el proyecto está cerrado.
        """
        nodes, links = await self._load_open_project(str(project_id))
        used = _used_ports(links)
        targets = [
            TargetNode(
                node_id=node["node_id"],
                name=node["name"],
                node_type=node["node_type"],
                started=node.get("status") == NODE_STARTED,
                ports=ports,
            )
            for node in nodes
            if node.get("node_type") not in EXCLUDED_NODE_TYPES
            and (ports := _ethernet_ports(node, used))
        ]
        return sorted(targets, key=lambda target: target.name.lower())

    def job(self, job_id: str) -> ForwardJobInfo:
        """Estado de un reenvío.

        :raises JobNotFoundError: Si no existe (o ya se olvidó).
        """
        return self._get_job(job_id).info()

    def current(self) -> ForwardJobInfo | None:
        """El reenvío en curso, si lo hay."""
        active = self._active()
        return active.info() if active else None

    # --- Acciones -----------------------------------------------------

    async def start(self, request: ForwardRequest) -> ForwardJobInfo:
        """Valida el pedido y lanza el reenvío en segundo plano.

        :returns: El reenvío recién creado (en ``preparing``).
        :raises ForwardingBusyError: Si ya hay uno en curso.
        :raises InvalidSelectionError: Si la selección no es válida.
        :raises UnsupportedCaptureError: Si la captura no es de Ethernet.
        :raises TargetNotFoundError: Si el nodo o el puerto no existen.
        :raises TargetUnavailableError: Si el nodo está detenido o el
            puerto ya tiene enlace.
        :raises InjectorError: Si el inyector no está en ejecución.
        """
        async with self._start_lock:
            if self._active() is not None:
                raise ForwardingBusyError(
                    "Ya hay un reenvío en curso. Espera a que termine o cancélalo."
                )
            capture = await self._packets.packets(request.capture_id)
            if capture.link_type != ETHERNET_LINK_TYPE:
                raise UnsupportedCaptureError(
                    "Solo se pueden reenviar capturas de enlaces Ethernet."
                )
            numbers = parse_selection(request.selection, len(capture.packets))
            chosen = [capture.packets[number - 1] for number in numbers]
            plan, target = await self._plan(request, chosen)
            await self._injector.ping()

            job = _Job(
                capture_id=request.capture_id,
                filename=capture.filename,
                target=target,
                total=len(plan.frames),
                estimated_seconds=round(plan.offsets[-1], 3),
                created_at=self._now(),
            )
            self._remember(job)
            job.task = asyncio.create_task(self._run(job, plan))
            return job.info()

    async def cancel(self, job_id: str) -> ForwardJobInfo:
        """Detiene un reenvío y espera a que se borre el Cloud temporal.

        Cancelar uno que ya terminó no hace nada; uno que ya está borrando
        su Cloud no se interrumpe (quedaría el Cloud): solo se espera.

        :raises JobNotFoundError: Si no existe.
        """
        job = self._get_job(job_id)
        if job.task is not None and not job.state.is_final:
            if not job.cancel_requested and not job.cleaning_up:
                job.cancel_requested = True
                job.task.cancel()
            await asyncio.wait({job.task})
        return job.info()

    async def aclose(self) -> None:
        """Cancela el reenvío en curso (al apagar el backend)."""
        active = self._active()
        if active is not None:
            await self.cancel(active.job_id)

    # --- Validación ---------------------------------------------------

    async def _load_open_project(self, project_id: str) -> tuple[list[Raw], list[Raw]]:
        try:
            project = await self._gns3.get_project(project_id)
        except Gns3Error as error:
            if error.status_code == 404:
                raise ProjectNotFoundError("El proyecto no existe en GNS3.") from error
            raise
        if project["status"] != PROJECT_OPENED:
            raise ProjectClosedError(
                f"El proyecto «{project['name']}» está cerrado. Ábrelo para continuar."
            )
        nodes, links = await asyncio.gather(
            self._gns3.list_nodes(project_id), self._gns3.list_links(project_id)
        )
        return nodes, links

    async def _plan(
        self, request: ForwardRequest, chosen: list[RawPacket]
    ) -> tuple[_Plan, str]:
        project_id = str(request.project_id)
        nodes, links = await self._load_open_project(project_id)
        node = next(
            (raw for raw in nodes if raw["node_id"] == str(request.node_id)), None
        )
        if node is None or node.get("node_type") in EXCLUDED_NODE_TYPES:
            raise TargetNotFoundError("El nodo de destino no existe en este proyecto.")
        port = next(
            (
                raw
                for raw in node.get("ports") or []
                if (raw["adapter_number"], raw["port_number"])
                == (request.adapter_number, request.port_number)
            ),
            None,
        )
        if port is None:
            raise TargetNotFoundError(f"«{node['name']}» no tiene ese puerto.")
        target = f"{node['name']} {port_name(port)}"
        if port.get("link_type", "ethernet") != "ethernet":
            raise TargetUnavailableError(f"{target} no es un puerto Ethernet.")
        if (node["node_id"], request.adapter_number, request.port_number) in _used_ports(links):
            raise TargetUnavailableError(
                f"{target} ya tiene un enlace. Elige un puerto libre."
            )
        if node.get("status") != NODE_STARTED:
            raise TargetUnavailableError(f"Inicia «{node['name']}» en GNS3.")
        plan = _Plan(
            project_id=project_id,
            target_node=node,
            adapter_number=request.adapter_number,
            port_number=request.port_number,
            frames=[packet.data for packet in chosen],
            offsets=schedule(chosen, request.timing, request.interval_ms),
        )
        return plan, target

    # --- Envío en segundo plano ---------------------------------------

    async def _run(self, job: _Job, plan: _Plan) -> None:
        # El estado final se fija hasta después de borrar el Cloud: mientras
        # exista, el puerto del túnel está ocupado y no debe empezar otro.
        cloud_id: str | None = None
        outcome = JobState.FAILED
        try:
            await self._remove_leftovers(plan.project_id)
            cloud_id = await self._create_cloud(plan)
            await self._sleep(self._settings.settle_seconds)
            job.state = JobState.SENDING
            await self._send(job, plan)
            outcome = JobState.FINISHED
        except asyncio.CancelledError:
            outcome = JobState.CANCELLED
        except InjectorError as error:
            job.error = str(error)
        except Gns3Error as error:
            logger.warning("El reenvío %s falló en GNS3: %s", job.job_id, error)
            job.error = f"GNS3 rechazó una operación del reenvío: {error}"
        except Exception:
            logger.exception("Fallo inesperado en el reenvío %s", job.job_id)
            job.error = "Fallo inesperado del reenvío."
        finally:
            job.cleaning_up = True
            if cloud_id is not None:
                await self._delete_cloud(job, plan.project_id, cloud_id)
            job.finished_at = self._now()
            job.state = outcome

    async def _remove_leftovers(self, project_id: str) -> None:
        """Borra los Cloud temporales que dejó un reenvío interrumpido."""
        for node in await self._gns3.list_nodes(project_id):
            if _is_temporary(node):
                logger.info("Borrando Cloud temporal sobrante %s", node["node_id"])
                await self._gns3.delete_node(project_id, node["node_id"])

    async def _create_cloud(self, plan: _Plan) -> str:
        settings = self._settings
        node = plan.target_node
        cloud = await self._gns3.create_node(plan.project_id, {
            "name": TEMP_CLOUD_NAME,
            "node_type": "cloud",
            "compute_id": settings.compute_id,
            # Junto al destino, para que se vea de dónde llegan las tramas.
            "x": int(node.get("x", 0)) - 150,
            "y": int(node.get("y", 0)),
            "properties": {"ports_mapping": [{
                "name": "Reenvío",
                "port_number": 0,
                "type": "udp",
                "lport": settings.cloud_port,
                "rhost": settings.tunnel_host,
                "rport": settings.source_port,
            }]},
        })
        cloud_id = cloud["node_id"]
        try:
            await self._gns3.create_link(plan.project_id, [
                {"node_id": cloud_id, "adapter_number": 0, "port_number": 0},
                {
                    "node_id": node["node_id"],
                    "adapter_number": plan.adapter_number,
                    "port_number": plan.port_number,
                },
            ])
            await self._gns3.start_node(plan.project_id, cloud_id)
        except BaseException:
            # Sin esto, ``_run`` no sabría qué Cloud borrar.
            await self._delete_quietly(plan.project_id, cloud_id)
            raise
        return cloud_id

    async def _send(self, job: _Job, plan: _Plan) -> None:
        settings = self._settings
        async with self._injector.session(
            settings.tunnel_host, settings.cloud_port, settings.source_port
        ) as session:
            started = self._clock()
            for frame, offset in zip(plan.frames, plan.offsets, strict=True):
                delay = started + offset - self._clock()
                if delay > 0:
                    await self._sleep(delay)
                await session.send(frame)
                job.sent += 1

    async def _delete_cloud(self, job: _Job, project_id: str, cloud_id: str) -> None:
        try:
            await self._gns3.delete_node(project_id, cloud_id)
        except Gns3Error as error:
            logger.warning("No se pudo borrar el Cloud temporal %s: %s", cloud_id, error)
            job.warning = (
                f"No se pudo borrar el nodo «{TEMP_CLOUD_NAME}» de GNS3; "
                "bórralo a mano (o se borrará en el siguiente reenvío)."
            )

    async def _delete_quietly(self, project_id: str, cloud_id: str) -> None:
        try:
            await self._gns3.delete_node(project_id, cloud_id)
        except Gns3Error as error:
            logger.warning("No se pudo borrar el Cloud temporal %s: %s", cloud_id, error)

    # --- Registro de reenvíos -----------------------------------------

    def _active(self) -> _Job | None:
        return next((job for job in self._jobs.values() if not job.state.is_final), None)

    def _get_job(self, job_id: str) -> _Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError("Ese reenvío no existe.")
        return job

    def _remember(self, job: _Job) -> None:
        self._jobs[job.job_id] = job
        while len(self._jobs) > MAX_KEPT_JOBS:
            oldest = next(iter(self._jobs))
            if not self._jobs[oldest].state.is_final:
                break
            del self._jobs[oldest]
