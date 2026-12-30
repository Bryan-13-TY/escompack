"""Consulta de proyectos y enlaces de GNS3 y comprobación previa a capturar."""

import asyncio
from typing import Any, Protocol
from uuid import UUID

from app.schemas.topology import Gns3Status, LinkInfo, ProjectInfo
from app.services.gns3_client import Gns3Error

Raw = dict[str, Any]
NODE_STARTED = "started"
PROJECT_OPENED = "opened"


class TopologyError(Exception):
    """La topología no está en condiciones de lo que se pidió."""


class ProjectNotFoundError(TopologyError):
    """El proyecto no existe en el controlador de GNS3."""


class LinkNotFoundError(TopologyError):
    """El enlace no existe en el proyecto."""


class ProjectClosedError(TopologyError):
    """El proyecto está cerrado."""


class NodesNotStartedError(TopologyError):
    """Algún nodo del enlace está detenido o suspendido."""


class LinkCapturingError(TopologyError):
    """El enlace ya tiene una captura activa."""


class ProjectBusyError(TopologyError):
    """El proyecto tiene una captura activa y no se puede cerrar."""


class TopologySource(Protocol):
    """Lo que se necesita de GNS3 (lo cumple `Gns3Client`)."""

    async def get_version(self) -> str: ...

    async def list_projects(self) -> list[Raw]: ...

    async def get_project(self, project_id: str) -> Raw: ...

    async def open_project(self, project_id: str) -> Raw: ...

    async def list_nodes(self, project_id: str) -> list[Raw]: ...

    async def list_links(self, project_id: str) -> list[Raw]: ...

    async def stop_nodes(self, project_id: str) -> None: ...

    async def close_project(self, project_id: str) -> None: ...


def _project_info(raw: Raw) -> ProjectInfo:
    return ProjectInfo(
        project_id=raw["project_id"], name=raw["name"], status=raw["status"]
    )


def _endpoint_label(endpoint: Raw, nodes: dict[str, Raw]) -> str:
    """Nombre del nodo y del puerto de un extremo, p. ej. `PC1 e0`."""
    node = nodes.get(endpoint["node_id"])
    if node is None:
        return "?"
    for port in node.get("ports", []):
        if (
            port.get("adapter_number") == endpoint.get("adapter_number")
            and port.get("port_number") == endpoint.get("port_number")
            and port.get("short_name")
        ):
            return f"{node['name']} {port['short_name']}"
    return node["name"]


def _link_label(link: Raw, nodes: dict[str, Raw]) -> str:
    return " ↔ ".join(_endpoint_label(end, nodes) for end in link["nodes"])


def _link_problem(link: Raw, nodes: dict[str, Raw]) -> TopologyError | None:
    """Primer motivo por el que el enlace no se puede capturar, si lo hay."""
    if link.get("capturing"):
        return LinkCapturingError(
            "El enlace ya tiene una captura activa. Detén esa captura en "
            "GNS3 antes de continuar."
        )
    stopped = [
        nodes[end["node_id"]]["name"]
        for end in link["nodes"]
        if end["node_id"] in nodes
        and nodes[end["node_id"]].get("status") != NODE_STARTED
    ]
    if stopped:
        return NodesNotStartedError(
            f"Inicia los nodos en GNS3: {', '.join(stopped)}."
        )
    return None


class TopologyService:
    """Consulta la topología de GNS3 con nombres legibles y valida capturas."""

    def __init__(self, source: TopologySource) -> None:
        self._source = source

    async def status(self) -> Gns3Status:
        """Comprueba la conexión con GNS3 pidiéndole su versión.

        Raises:
            Gns3Error: GNS3 no responde o rechaza el usuario y la contraseña.
        """
        return Gns3Status(connected=True, version=await self._source.get_version())

    async def list_projects(self) -> list[ProjectInfo]:
        """Lista los proyectos, ordenados por nombre."""
        projects = [_project_info(raw) for raw in await self._source.list_projects()]
        return sorted(projects, key=lambda project: project.name.lower())

    async def open_project(self, project_id: UUID) -> ProjectInfo:
        """Abre un proyecto cerrado (si ya estaba abierto, no cambia nada)."""
        await self._get_project(project_id)
        return _project_info(await self._source.open_project(str(project_id)))

    async def close_project(self, project_id: UUID) -> ProjectInfo:
        """Detiene los nodos de un proyecto y lo cierra en el controlador.

        Sirve cuando la interfaz gráfica de GNS3 deja un proyecto abierto en
        el controlador aunque el usuario ya lo cerró. Se detienen los nodos
        antes de cerrar (el mismo orden que la limpieza de
        `TopologyDeployService`). Si ya estaba cerrado, no cambia nada.

        :param project_id: Proyecto que se cierra.
        :returns: El proyecto con su estado actualizado.
        :raises ProjectNotFoundError: El proyecto no existe.
        :raises ProjectBusyError: Algún enlace tiene una captura activa
            (de ESCOMPack o de GNS3).
        """
        project = await self._get_project(project_id)
        if project["status"] != PROJECT_OPENED:
            return _project_info(project)
        links = await self._source.list_links(str(project_id))
        if any(link.get("capturing") for link in links):
            raise ProjectBusyError(
                f"El proyecto «{project['name']}» tiene una captura activa. "
                "Detenla antes de cerrarlo."
            )
        await self._source.stop_nodes(str(project_id))
        await self._source.close_project(str(project_id))
        return _project_info(await self._source.get_project(str(project_id)))

    async def list_links(self, project_id: UUID) -> list[LinkInfo]:
        """Lista los enlaces de un proyecto abierto, con su estado."""
        nodes, links = await self._load_open_project(project_id)
        infos = []
        for link in links:
            problem = _link_problem(link, nodes)
            infos.append(
                LinkInfo(
                    link_id=link["link_id"],
                    label=_link_label(link, nodes),
                    capturable=problem is None,
                    blocked_reason=str(problem) if problem else None,
                )
            )
        return sorted(infos, key=lambda info: info.label)

    async def ensure_capturable(self, project_id: UUID, link_id: UUID) -> None:
        """Comprueba que se puede capturar en el enlace.

        Raises:
            ProjectNotFoundError: El proyecto no existe.
            ProjectClosedError: El proyecto está cerrado.
            LinkNotFoundError: El enlace no existe en el proyecto.
            LinkCapturingError: El enlace ya tiene una captura activa.
            NodesNotStartedError: Algún nodo del enlace no está iniciado.
        """
        nodes, links = await self._load_open_project(project_id)
        link = next((raw for raw in links if raw["link_id"] == str(link_id)), None)
        if link is None:
            raise LinkNotFoundError("El enlace no existe en este proyecto.")
        problem = _link_problem(link, nodes)
        if problem is not None:
            raise problem

    async def _get_project(self, project_id: UUID) -> Raw:
        try:
            return await self._source.get_project(str(project_id))
        except Gns3Error as error:
            if error.status_code == 404:
                raise ProjectNotFoundError(
                    "El proyecto no existe en GNS3."
                ) from error
            raise

    async def _load_open_project(
        self, project_id: UUID
    ) -> tuple[dict[str, Raw], list[Raw]]:
        """Devuelve los nodos (por id) y los enlaces de un proyecto abierto."""
        project = await self._get_project(project_id)
        if project["status"] != PROJECT_OPENED:
            raise ProjectClosedError(
                f"El proyecto «{project['name']}» está cerrado. Ábrelo para continuar."
            )
        raw_nodes, links = await asyncio.gather(
            self._source.list_nodes(str(project_id)),
            self._source.list_links(str(project_id)),
        )
        return {node["node_id"]: node for node in raw_nodes}, links
