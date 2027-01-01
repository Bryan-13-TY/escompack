"""Cliente asíncrono para la API v2 del controlador de GNS3."""

from collections.abc import AsyncGenerator
from functools import cache
from typing import Any, Self

import httpx
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATA_LINK_TYPE = "DLT_EN10MB"  # Ethernet
# Abrir un proyecto carga sus nodos y puede tardar más que otras peticiones.
OPEN_PROJECT_TIMEOUT = 60.0
#: Arrancar o detener todos los nodos espera a cada uno (varios routers tardan).
NODES_TIMEOUT = 180.0


class Gns3Error(Exception):
    """Fallo al comunicarse con el controlador de GNS3.

    Attributes:
        status_code: Código HTTP de la respuesta de GNS3, o `None` si el
            fallo ocurrió antes de recibir una respuesta (red, tiempo).
    """

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class Gns3Settings(BaseSettings):
    """Configuración del controlador, leída de variables `GNS3_*`."""

    model_config = SettingsConfigDict(
        env_prefix="GNS3_", env_file=".env", extra="ignore"
    )

    #: GNS3 en la misma computadora, visto desde el contenedor del backend
    #: (Docker Desktop). Fuera de Docker (venv, ``make``) se usa ``GNS3_URL``.
    url: str = "http://host.docker.internal:3080"
    user: str | None = None
    password: SecretStr | None = None
    compute_id: str = "local"
    request_timeout: float = 10.0


@cache
def get_gns3_settings() -> Gns3Settings:
    """Devuelve la configuración, creada una sola vez."""
    return Gns3Settings()


class Gns3Client:
    """Cliente de la API v2 de GNS3 centrado en la captura de enlaces.

    Todos los servicios comparten una sola instancia. Para cambiar de URL,
    usuario o contraseña sin reiniciar el backend se usa
    :meth:`reconfigure`, que cambia el cliente HTTP interno.
    """

    def __init__(
        self,
        settings: Gns3Settings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._transport = transport
        self._timeout = settings.request_timeout
        self._settings = settings
        self._client = self._build(settings)
        # Clientes reemplazados: se cierran al apagar, no al cambiar, porque
        # una captura en curso puede seguir leyendo su flujo PCAP con ellos.
        self._retired: list[httpx.AsyncClient] = []

    def _build(self, settings: Gns3Settings) -> httpx.AsyncClient:
        auth = (
            httpx.BasicAuth(settings.user, settings.password.get_secret_value())
            if settings.user and settings.password
            else None
        )
        return httpx.AsyncClient(
            base_url=f"{settings.url}/v2",
            auth=auth,
            timeout=settings.request_timeout,
            transport=self._transport,
        )

    @property
    def settings(self) -> Gns3Settings:
        """La configuración con la que se hacen las peticiones."""
        return self._settings

    def reconfigure(self, settings: Gns3Settings) -> None:
        """Usa otra URL, usuario o contraseña desde la siguiente petición.

        Las peticiones ya iniciadas terminan con el cliente anterior.

        :param settings: La configuración nueva.
        """
        self._retired.append(self._client)
        self._client = self._build(settings)
        self._settings = settings
        self._timeout = settings.request_timeout

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Cierra las conexiones abiertas, también las de clientes anteriores."""
        for client in (*self._retired, self._client):
            await client.aclose()
        self._retired.clear()

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Envía una petición y traduce los errores a `Gns3Error`."""
        try:
            response = await self._client.request(method, path, **kwargs)
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise Gns3Error(
                f"GNS3 respondió {error.response.status_code}: "
                f"{error.response.text}",
                status_code=error.response.status_code,
            ) from error
        except httpx.HTTPError as error:
            raise Gns3Error(f"No se pudo contactar con GNS3: {error}") from error
        return response

    async def get_version(self) -> str:
        """Devuelve la versión del controlador."""
        response = await self._request("GET", "/version")
        return response.json()["version"]

    async def list_projects(self) -> list[dict[str, Any]]:
        """Lista los proyectos conocidos por el controlador."""
        response = await self._request("GET", "/projects")
        return response.json()

    async def get_project(self, project_id: str) -> dict[str, Any]:
        """Devuelve un proyecto (incluye su estado `opened` o `closed`)."""
        response = await self._request("GET", f"/projects/{project_id}")
        return response.json()

    async def open_project(self, project_id: str) -> dict[str, Any]:
        """Abre un proyecto y devuelve su estado actualizado."""
        response = await self._request(
            "POST",
            f"/projects/{project_id}/open",
            json={},
            timeout=OPEN_PROJECT_TIMEOUT,
        )
        return response.json()

    async def list_nodes(self, project_id: str) -> list[dict[str, Any]]:
        """Lista los nodos de un proyecto abierto."""
        response = await self._request("GET", f"/projects/{project_id}/nodes")
        return response.json()

    async def list_links(self, project_id: str) -> list[dict[str, Any]]:
        """Lista los enlaces de un proyecto."""
        response = await self._request("GET", f"/projects/{project_id}/links")
        return response.json()

    async def create_node(self, project_id: str, node: dict[str, Any]) -> dict[str, Any]:
        """Crea un nodo (``name``, ``node_type``, ``compute_id``, ``properties``…)."""
        response = await self._request("POST", f"/projects/{project_id}/nodes", json=node)
        return response.json()

    async def start_node(self, project_id: str, node_id: str) -> None:
        """Arranca un nodo."""
        await self._request(
            "POST", f"/projects/{project_id}/nodes/{node_id}/start", json={}
        )

    async def delete_node(self, project_id: str, node_id: str) -> None:
        """Borra un nodo; GNS3 borra también sus enlaces."""
        await self._request("DELETE", f"/projects/{project_id}/nodes/{node_id}")

    async def create_link(
        self, project_id: str, endpoints: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Crea un enlace entre dos puertos (``node_id``, ``adapter_number``, ``port_number``)."""
        response = await self._request(
            "POST", f"/projects/{project_id}/links", json={"nodes": endpoints}
        )
        return response.json()

    async def list_templates(self) -> list[dict[str, Any]]:
        """Lista las plantillas de nodos instaladas (``template_id``, ``name``…)."""
        response = await self._request("GET", "/templates")
        return response.json()

    async def create_project(
        self, name: str, *, show_interface_labels: bool = False
    ) -> dict[str, Any]:
        """Crea un proyecto vacío; GNS3 lo deja abierto.

        :param name: Nombre del proyecto.
        :param show_interface_labels: Muestra en la interfaz de GNS3 el
            nombre del puerto en cada extremo de los enlaces (lo mismo que
            *Show/Hide interface labels* de su barra de herramientas).
        """
        body = {"name": name, "show_interface_labels": show_interface_labels}
        response = await self._request("POST", "/projects", json=body)
        return response.json()

    async def create_drawing(
        self, project_id: str, svg: str, x: int, y: int
    ) -> dict[str, Any]:
        """Crea un dibujo en el lienzo, p. ej. una nota (un SVG con ``<text>``)."""
        response = await self._request(
            "POST",
            f"/projects/{project_id}/drawings",
            json={"svg": svg, "x": x, "y": y, "z": 1},
        )
        return response.json()

    async def stop_nodes(self, project_id: str) -> None:
        """Detiene todos los nodos de un proyecto."""
        await self._request(
            "POST", f"/projects/{project_id}/nodes/stop", json={}, timeout=NODES_TIMEOUT
        )

    async def close_project(self, project_id: str) -> None:
        """Cierra un proyecto abierto."""
        await self._request("POST", f"/projects/{project_id}/close", json={})

    async def delete_project(self, project_id: str) -> None:
        """Borra un proyecto con sus archivos (conviene cerrarlo antes)."""
        await self._request("DELETE", f"/projects/{project_id}")

    async def create_node_from_template(
        self, project_id: str, template_id: str, placement: dict[str, Any]
    ) -> dict[str, Any]:
        """Crea un nodo desde una plantilla (``name``, ``x``, ``y``, ``compute_id``)."""
        response = await self._request(
            "POST", f"/projects/{project_id}/templates/{template_id}", json=placement
        )
        return response.json()

    async def write_node_file(
        self, project_id: str, node_id: str, path: str, content: str
    ) -> None:
        """Escribe un archivo del nodo, p. ej. su ``startup.vpc`` o *startup-config*."""
        await self._request(
            "POST",
            f"/projects/{project_id}/nodes/{node_id}/files/{path}",
            content=content.encode(),
        )

    async def start_nodes(self, project_id: str) -> None:
        """Arranca todos los nodos de un proyecto."""
        await self._request(
            "POST", f"/projects/{project_id}/nodes/start", json={}, timeout=NODES_TIMEOUT
        )

    async def start_capture(
        self,
        project_id: str,
        link_id: str,
        data_link_type: str = DEFAULT_DATA_LINK_TYPE,
    ) -> None:
        """Inicia la captura de tráfico en un enlace."""
        await self._request(
            "POST",
            f"/projects/{project_id}/links/{link_id}/start_capture",
            json={"data_link_type": data_link_type},
        )

    async def stop_capture(self, project_id: str, link_id: str) -> None:
        """Detiene la captura de tráfico en un enlace."""
        await self._request(
            "POST", f"/projects/{project_id}/links/{link_id}/stop_capture"
        )

    async def stream_pcap(
        self, project_id: str, link_id: str
    ) -> AsyncGenerator[bytes, None]:
        """Entrega, en vivo, los bytes del PCAP de un enlace en captura."""
        url = f"/projects/{project_id}/links/{link_id}/pcap"
        timeout = httpx.Timeout(self._timeout, read=None)
        try:
            async with self._client.stream("GET", url, timeout=timeout) as response:
                if response.is_error:
                    await response.aread()
                    raise Gns3Error(
                        f"GNS3 respondió {response.status_code}: {response.text}",
                        status_code=response.status_code,
                    )
                async for chunk in response.aiter_bytes():
                    yield chunk
        except httpx.HTTPError as error:
            raise Gns3Error(f"Se interrumpió el flujo PCAP: {error}") from error
