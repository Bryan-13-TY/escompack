"""Despliegue en GNS3 de una topología escrita en el lenguaje descriptivo.

Pasos de un despliegue:

1. Antes de responder: se vuelve a analizar el texto (el servidor no confía
   en el modelo que tenga el navegador); si tiene errores, no se crea nada.
   Se buscan las plantillas de GNS3 de cada tipo de equipo y se elige un
   nombre de proyecto que no exista.
2. En segundo plano (``creating``):
   - se crea el proyecto, que GNS3 deja abierto;
   - se crea cada nodo desde su plantilla, con su nombre y la posición que
     calculó la disposición automática;
   - se escribe su configuración: la *startup-config* de un router en
     ``configs/i<dynamips_id>_startup-config.cfg`` y el script de una VPCS
     en ``startup.vpc``;
   - se crean los enlaces con el adaptador y el puerto del catálogo, y en
     cada extremo una etiqueta con el nombre del puerto (``f1/0``, ``e0``);
     el proyecto se crea con ``show_interface_labels`` para que se vean;
   - si algún equipo tiene IP, se agrega una nota con todas las direcciones
     (:mod:`.topology_builder.note`).
3. Si se pidió (``starting``), se arrancan todos los nodos.
4. Si algo falla o se cancela, se borra el proyecto creado (detener los
   nodos → cerrar → borrar) y **solo después** se fija el estado final.

Solo hay un despliegue a la vez: crear varios proyectos con routers a la
vez cargaría la GNS3 VM sin necesidad.
"""

import asyncio
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from app.schemas.topology_builder import DeployJobInfo, DeployRequest, DeployState, as_tuples

from .gns3_client import Gns3Error
from .topology_builder import (
    CATALOG,
    DEFAULT_MAX_ROUTERS,
    Analysis,
    DeviceKind,
    Note,
    Severity,
    address_note,
    analyze,
)
from .topology_builder.model import Device

logger = logging.getLogger(__name__)

Raw = dict[str, Any]

#: Nombre del proyecto si la topología no tiene ``topologia "…"``.
DEFAULT_PROJECT_NAME = "Topología ESCOMPack"
#: Caracteres que GNS3 no admite en el nombre de la carpeta del proyecto.
_UNSAFE_NAME = re.compile(r'[\\/:*?"<>|]')
MAX_NAME_SUFFIX = 99
MAX_KEPT_JOBS = 20
VPCS_SCRIPT = "startup.vpc"
#: Estilo de las etiquetas de interfaz: el mismo que pone GNS3 por defecto.
LABEL_STYLE = (
    "font-family: TypeWriter;font-size: 10.0;font-weight: bold;"
    "fill: #000000;fill-opacity: 1.0;"
)
#: Lo que se muestra al terminar, según cómo terminó.
_FINAL_STEPS = {
    DeployState.FINISHED: "Topología creada.",
    DeployState.CANCELLED: "Cancelado; no quedó nada en GNS3.",
    DeployState.FAILED: "No se pudo crear la topología.",
}


class TopologyDeployError(Exception):
    """Error del despliegue con un mensaje para el usuario."""


class InvalidTopologyError(TopologyDeployError):
    """El texto tiene errores: no se crea nada."""


class MissingTemplateError(TopologyDeployError):
    """Falta en GNS3 la plantilla de un tipo de equipo."""


class DeployBusyError(TopologyDeployError):
    """Ya hay un despliegue en curso."""


class DeployNotFoundError(TopologyDeployError):
    """No hay un despliegue con ese identificador."""


class DeployGns3(Protocol):
    """Lo que el despliegue usa de :class:`~.gns3_client.Gns3Client`."""

    async def list_projects(self) -> list[Raw]: ...
    async def list_templates(self) -> list[Raw]: ...
    async def create_project(self, name: str, *, show_interface_labels: bool = False) -> Raw: ...
    async def create_node_from_template(
        self, project_id: str, template_id: str, placement: Raw
    ) -> Raw: ...
    async def write_node_file(
        self, project_id: str, node_id: str, path: str, content: str
    ) -> None: ...
    async def create_link(self, project_id: str, endpoints: list[Raw]) -> Raw: ...
    async def create_drawing(self, project_id: str, svg: str, x: int, y: int) -> Raw: ...
    async def start_nodes(self, project_id: str) -> None: ...
    async def stop_nodes(self, project_id: str) -> None: ...
    async def close_project(self, project_id: str) -> None: ...
    async def delete_project(self, project_id: str) -> None: ...


@dataclass(frozen=True, slots=True)
class DeploySettings:
    """Dónde y con qué límites se despliega.

    :ivar compute_id: Servidor de GNS3 para las plantillas que no fijan uno
        (switch, hub y VPCS son integradas y no lo fijan).
    :ivar max_routers: Routers que admite una topología.
    """

    compute_id: str = "vm"
    max_routers: int = DEFAULT_MAX_ROUTERS


def project_name(wanted: str | None, existing: set[str]) -> str:
    """Nombre de proyecto válido y sin repetir.

    Cambia por «-» los caracteres que GNS3 no admite en una carpeta y, si
    el nombre ya existe, le agrega « (2)», « (3)»…

    :param wanted: El nombre de la topología, si tiene.
    :param existing: Nombres de los proyectos que ya hay en GNS3.
    :raises TopologyDeployError: Si están ocupados todos los sufijos.
    """
    base = _UNSAFE_NAME.sub("-", wanted or DEFAULT_PROJECT_NAME).strip() or DEFAULT_PROJECT_NAME
    if base not in existing:
        return base
    for suffix in range(2, MAX_NAME_SUFFIX + 1):
        candidate = f"{base} ({suffix})"
        if candidate not in existing:
            return candidate
    raise TopologyDeployError(f"Ya hay demasiados proyectos llamados «{base}»; cambia el nombre.")


def _first_error(analysis: Analysis) -> str:
    errors = [issue for issue in analysis.issues if issue.severity is Severity.ERROR]
    first = errors[0]
    where = f"en la línea {first.line}" if first.line else "en la topología"
    count = "un error" if len(errors) == 1 else f"{len(errors)} errores"
    return f"La topología tiene {count} (el primero, {where}: {first.message}). Corrígelos antes de crearla."


@dataclass(slots=True)
class _Job:
    """Despliegue en curso o terminado; :meth:`info` lo expone a la API."""

    project_name: str
    total: int
    created_at: datetime
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    project_id: str | None = None
    state: DeployState = DeployState.CREATING
    step: str = "Creando el proyecto…"
    done: int = 0
    error: str | None = None
    warning: str | None = None
    finished_at: datetime | None = None
    task: asyncio.Task[None] | None = None
    cancel_requested: bool = False
    cleaning_up: bool = False

    def info(self) -> DeployJobInfo:
        return DeployJobInfo(
            job_id=self.job_id,
            project_name=self.project_name,
            project_id=self.project_id,
            state=self.state,
            step=self.step,
            done=self.done,
            total=self.total,
            error=self.error,
            warning=self.warning,
            created_at=self.created_at,
            finished_at=self.finished_at,
        )

    def advance(self, step: str) -> None:
        self.done += 1
        self.step = step


@dataclass(frozen=True, slots=True)
class _Plan:
    """Lo validado que necesita el despliegue en segundo plano.

    :ivar analysis: La topología analizada, sin errores.
    :ivar templates: Plantilla de GNS3 por tipo de equipo.
    :ivar start_nodes: Si se arrancan los nodos al final.
    :ivar note: Nota con las direcciones IP, si alguien tiene IP.
    """

    analysis: Analysis
    templates: dict[DeviceKind, Raw]
    start_nodes: bool
    note: Note | None = None


class TopologyDeployService:
    """Valida, lanza, sigue y cancela despliegues de topologías.

    :param gns3: Cliente de GNS3.
    :param settings: Servidor de GNS3 y límites.
    :param now: Fecha y hora actuales, para los registros.
    """

    def __init__(
        self,
        gns3: DeployGns3,
        settings: DeploySettings | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._gns3 = gns3
        self._settings = settings or DeploySettings()
        self._now = now
        self._jobs: dict[str, _Job] = {}
        self._start_lock = asyncio.Lock()

    # --- Consultas ----------------------------------------------------

    def job(self, job_id: str) -> DeployJobInfo:
        """Estado de un despliegue.

        :raises DeployNotFoundError: Si no existe (o ya se olvidó).
        """
        return self._get_job(job_id).info()

    def current(self) -> DeployJobInfo | None:
        """El despliegue en curso, si lo hay."""
        active = self._active()
        return active.info() if active else None

    async def missing_templates(self) -> list[str]:
        """Plantillas del catálogo que GNS3 todavía no tiene.

        Switch, hub y VPCS vienen integradas en GNS3; el c7200 no: el
        usuario la crea con la imagen de IOS (``Edit > Preferences >
        Dynamips > IOS routers``) y debe llamarse igual que en el catálogo.

        :returns: Nombres de plantilla que faltan, en orden alfabético.
        :raises Gns3Error: Si GNS3 no responde.
        """
        present = {template["name"] for template in await self._gns3.list_templates()}
        return sorted({spec.template for spec in CATALOG.values()} - present)

    # --- Acciones -----------------------------------------------------

    async def start(self, request: DeployRequest) -> DeployJobInfo:
        """Valida el texto y lanza el despliegue en segundo plano.

        :returns: El despliegue recién creado (en ``creating``).
        :raises DeployBusyError: Si ya hay uno en curso.
        :raises InvalidTopologyError: Si el texto tiene errores.
        :raises MissingTemplateError: Si falta una plantilla en GNS3.
        :raises Gns3Error: Si GNS3 no responde.
        """
        async with self._start_lock:
            if self._active() is not None:
                raise DeployBusyError(
                    "Ya se está creando una topología. Espera a que termine o cancélala."
                )
            analysis = analyze(
                request.text, self._settings.max_routers, as_tuples(request.positions)
            )
            if not analysis.ok:
                raise InvalidTopologyError(_first_error(analysis))
            topology = analysis.topology
            templates = await self._templates({d.kind for d in topology.devices.values()})
            existing = {project["name"] for project in await self._gns3.list_projects()}
            name = project_name(topology.name, existing)

            configured = sum(1 for d in topology.devices.values() if d.config is not None)
            note = address_note(topology)
            total = len(topology.devices) + configured + len(topology.links)
            total += int(note is not None) + int(request.start_nodes)
            job = _Job(project_name=name, total=total, created_at=self._now())
            self._remember(job)
            plan = _Plan(analysis, templates, request.start_nodes, note)
            job.task = asyncio.create_task(self._run(job, plan))
            return job.info()

    async def cancel(self, job_id: str) -> DeployJobInfo:
        """Detiene un despliegue y espera a que se borre su proyecto.

        Cancelar uno que ya terminó no hace nada; uno que ya está borrando
        su proyecto no se interrumpe: solo se espera.

        :raises DeployNotFoundError: Si no existe.
        """
        job = self._get_job(job_id)
        if job.task is not None and not job.state.is_final:
            if not job.cancel_requested and not job.cleaning_up:
                job.cancel_requested = True
                job.task.cancel()
            await asyncio.wait({job.task})
        return job.info()

    async def aclose(self) -> None:
        """Cancela el despliegue en curso (al apagar el backend)."""
        active = self._active()
        if active is not None:
            await self.cancel(active.job_id)

    # --- Validación ---------------------------------------------------

    async def _templates(self, kinds: set[DeviceKind]) -> dict[DeviceKind, Raw]:
        by_name = {template["name"]: template for template in await self._gns3.list_templates()}
        found: dict[DeviceKind, Raw] = {}
        for kind in sorted(kinds):
            wanted = CATALOG[kind].template
            if wanted not in by_name:
                raise MissingTemplateError(
                    f"Falta la plantilla «{wanted}» en GNS3; instálala o revisa su nombre."
                )
            found[kind] = by_name[wanted]
        return found

    # --- Despliegue en segundo plano ----------------------------------

    async def _run(self, job: _Job, plan: _Plan) -> None:
        outcome = DeployState.FAILED
        try:
            project = await self._gns3.create_project(
                job.project_name, show_interface_labels=True
            )
            job.project_id = project["project_id"]
            node_ids = await self._create_nodes(job, plan)
            await self._create_links(job, plan, node_ids)
            if plan.note is not None:
                job.step = "Agregando la nota de direcciones…"
                note = plan.note
                await self._gns3.create_drawing(job.project_id, note.svg, note.x, note.y)
                job.advance("Nota de direcciones agregada.")
            if plan.start_nodes:
                job.state = DeployState.STARTING
                job.step = "Arrancando los nodos…"
                await self._gns3.start_nodes(job.project_id)
                job.advance("Nodos arrancados.")
            outcome = DeployState.FINISHED
        except asyncio.CancelledError:
            outcome = DeployState.CANCELLED
        except Gns3Error as error:
            logger.warning("El despliegue %s falló en GNS3: %s", job.job_id, error)
            job.error = f"GNS3 rechazó una operación ({job.step.rstrip('…')}): {error}"
        except Exception:
            logger.exception("Fallo inesperado en el despliegue %s", job.job_id)
            job.error = "Fallo inesperado al crear la topología."
        finally:
            job.cleaning_up = True
            if outcome is not DeployState.FINISHED and job.project_id is not None:
                job.step = "Borrando el proyecto incompleto…"
                await self._remove_project(job, job.project_id)
                job.project_id = None
            job.step = _FINAL_STEPS[outcome]
            job.finished_at = self._now()
            job.state = outcome

    async def _create_nodes(self, job: _Job, plan: _Plan) -> dict[str, str]:
        assert job.project_id is not None
        node_ids: dict[str, str] = {}
        for device in plan.analysis.topology.devices.values():
            job.step = f"Creando {device.name}…"
            template = plan.templates[device.kind]
            node = await self._gns3.create_node_from_template(
                job.project_id,
                template["template_id"],
                {
                    "name": device.name,
                    "x": device.x,
                    "y": device.y,
                    "compute_id": template.get("compute_id") or self._settings.compute_id,
                },
            )
            node_ids[device.name] = node["node_id"]
            job.advance(f"{device.name} creado.")
            if device.config is not None:
                job.step = f"Configurando {device.name}…"
                await self._gns3.write_node_file(
                    job.project_id, node["node_id"], _config_path(device, node), device.config
                )
                job.advance(f"{device.name} configurado.")
        return node_ids

    async def _create_links(self, job: _Job, plan: _Plan, node_ids: dict[str, str]) -> None:
        assert job.project_id is not None
        devices = plan.analysis.topology.devices
        for link in plan.analysis.topology.links:
            job.step = f"Conectando {link.a.device} {link.a.port} con {link.b.device} {link.b.port}…"
            endpoints = []
            for end in (link.a, link.b):
                port = devices[end.device].interfaces[end.port].spec
                # Sin etiqueta, GNS3 escribe «adaptador/puerto» (`1/0`); se usa
                # el nombre del lenguaje (`f1/0`, `e0`). Sin `x`/`y`, la
                # interfaz de GNS3 la deja en su posición por defecto.
                endpoints.append(
                    {
                        "node_id": node_ids[end.device],
                        "adapter_number": port.adapter,
                        "port_number": port.port,
                        "label": {"text": end.port, "style": LABEL_STYLE},
                    }
                )
            await self._gns3.create_link(job.project_id, endpoints)
            job.advance(f"{link.a.device} y {link.b.device} conectados.")

    async def _remove_project(self, job: _Job, project_id: str) -> None:
        """Borra un proyecto incompleto: detener nodos → cerrar → borrar."""
        for step in (self._gns3.stop_nodes, self._gns3.close_project):
            try:
                await step(project_id)
            except Gns3Error as error:
                logger.info("Al borrar el proyecto %s: %s", project_id, error)
        try:
            await self._gns3.delete_project(project_id)
        except Gns3Error as error:
            logger.warning("No se pudo borrar el proyecto %s: %s", project_id, error)
            job.warning = (
                f"No se pudo borrar el proyecto incompleto «{job.project_name}» de GNS3; "
                "bórralo a mano."
            )

    # --- Registro de despliegues --------------------------------------

    def _active(self) -> _Job | None:
        return next((job for job in self._jobs.values() if not job.state.is_final), None)

    def _get_job(self, job_id: str) -> _Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise DeployNotFoundError("Ese despliegue no existe.")
        return job

    def _remember(self, job: _Job) -> None:
        self._jobs[job.job_id] = job
        while len(self._jobs) > MAX_KEPT_JOBS:
            oldest = next(iter(self._jobs))
            if not self._jobs[oldest].state.is_final:
                break
            del self._jobs[oldest]


def _config_path(device: Device, node: Raw) -> str:
    """Dónde guarda GNS3 la configuración inicial de cada tipo de nodo."""
    if device.kind is DeviceKind.ROUTER:
        dynamips_id = node["properties"]["dynamips_id"]
        return f"configs/i{dynamips_id}_startup-config.cfg"
    return VPCS_SCRIPT
