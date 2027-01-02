"""Configuración general de la aplicación, leída del entorno."""

from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Variables `ESCOMPACK_*` (o su valor por defecto)."""

    model_config = SettingsConfigDict(
        env_prefix="ESCOMPACK_", env_file=".env", extra="ignore"
    )

    captures_dir: Path = Path("captures")
    mongo_url: str = "mongodb://mongodb:27017"
    #: Clave de AES-256-GCM de los secretos guardados en MongoDB (la
    #: contraseña de GNS3). Vive en un volumen de Docker, fuera del
    #: repositorio; se crea sola la primera vez.
    secret_key_file: Path = Path("/var/lib/escompack/secret.key")

    # Reenvío a GNS3 (ver ``app.services.forwarding``).
    #: Dónde escucha el inyector (``scripts/injector.py``) visto desde el backend.
    injector_host: str = "host.docker.internal"
    injector_port: int = 8765
    #: Servidor de GNS3 donde se crea el Cloud temporal: el de Windows, que
    #: comparte ``127.0.0.1`` con WSL.
    forwarding_compute_id: str = "local"
    #: Dirección del túnel UDP entre el inyector y el Cloud (vista desde ambos).
    forwarding_tunnel_host: str = "127.0.0.1"
    #: Puerto UDP donde el Cloud recibe las tramas (``lport``).
    forwarding_cloud_port: int = 20500
    #: Puerto UDP desde el que manda el inyector (``rport`` del Cloud).
    forwarding_source_port: int = 31500
    #: Segundos de espera tras arrancar el Cloud, para que uBridge abra el túnel.
    forwarding_settle_seconds: float = 1.0

    # Constructor de topologías (ver ``app.services.topology_builder``).
    #: Routers por topología: cada c7200 ocupa 512 MB de RAM en la GNS3 VM.
    topology_max_routers: int = 6
    #: Servidor de GNS3 para switches, hubs y VPCS (las plantillas integradas
    #: no fijan uno). El c7200 usa el de su plantilla.
    topology_compute_id: str = "vm"
    #: Carpeta con la imagen de IOS del router c7200 que se ofrece para
    #: descargar (``backend/descargas/`` en el repositorio; fuera de git por
    #: la licencia de Cisco). Ver ``app.services.router_image``.
    router_image_dir: Path = Path("descargas")


@cache
def get_app_settings() -> AppSettings:
    """Devuelve la configuración, creada una sola vez."""
    return AppSettings()
