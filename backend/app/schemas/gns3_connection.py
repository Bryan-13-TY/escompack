"""Entrada y salida de la API de la conexión con GNS3."""

from datetime import datetime

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.gns3_connection import ConnectionSource


class Gns3ConnectionOut(BaseModel):
    """Conexión que se usa ahora. **Nunca** incluye la contraseña.

    Attributes:
        url: URL del servidor de GNS3.
        user: Usuario, o `None` si GNS3 no pide autenticación.
        password_set: Si hay una contraseña guardada.
        source: `saved` (del formulario) o `env` (de `backend/.env`).
        updated_at: Cuándo se guardó desde el formulario.
        notice: Aviso para el usuario, si lo hay.
    """

    model_config = ConfigDict(frozen=True)

    url: str
    user: str | None
    password_set: bool
    source: ConnectionSource
    updated_at: datetime | None
    notice: str | None


class Gns3ConnectionUpdate(BaseModel):
    """Datos nuevos de la conexión.

    Attributes:
        url: `http://` o `https://`, servidor y puerto; sin ruta.
        user: Usuario; vacío si GNS3 no pide autenticación.
        password: Contraseña nueva; `null` conserva la guardada.
    """

    url: str = Field(max_length=200)
    user: str = Field(default="", max_length=100)
    password: str | None = Field(default=None, max_length=200)

    @field_validator("url")
    @classmethod
    def _normalize_url(cls, value: str) -> str:
        try:
            url = httpx.URL(value.strip())
        except httpx.InvalidURL as error:
            raise ValueError("Escribe una URL como http://host.docker.internal:3080.") from error
        if url.scheme not in ("http", "https") or not url.host:
            raise ValueError("La URL debe empezar con http:// o https:// y tener servidor.")
        if url.path not in ("", "/") or url.query or url.fragment:
            raise ValueError("Escribe solo el servidor y el puerto, sin ruta (sin /v2).")
        port = f":{url.port}" if url.port else ""
        return f"{url.scheme}://{url.host}{port}"

    @field_validator("user")
    @classmethod
    def _strip_user(cls, value: str) -> str:
        return value.strip()


class Gns3ConnectionCheck(BaseModel):
    """Resultado de probar la conexión al guardar.

    Attributes:
        reachable: Si GNS3 respondió (si no, se guardó igual).
        version: Versión de GNS3, si respondió.
        message: Texto para el usuario.
    """

    reachable: bool
    version: str | None
    message: str


class Gns3ConnectionSaved(BaseModel):
    """Respuesta de guardar: lo guardado y la prueba de conexión."""

    connection: Gns3ConnectionOut
    check: Gns3ConnectionCheck
