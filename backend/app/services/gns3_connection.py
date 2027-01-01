"""Conexión con GNS3 configurable desde la interfaz.

El usuario escribe la URL, el usuario y la contraseña del servidor de GNS3
en un formulario; ya no tiene que editar ``backend/.env``. Al guardar:

1. Se prueba la conexión pidiendo ``GET /v2/version`` con esos datos. Si
   GNS3 **rechaza** el usuario o la contraseña (401), si en esa URL
   responde otro servicio o si la versión no es 2.2, no se guarda nada.
   Si GNS3 **no responde** (apagado, URL mal escrita), se guarda de todos
   modos y se avisa: el usuario puede configurar antes de abrir GNS3.
2. Se guarda en MongoDB (colección ``settings``, documento ``gns3``) con la
   contraseña cifrada con AES-256-GCM (:mod:`app.core.secret_box`).
3. El cliente compartido de GNS3 empieza a usar los datos nuevos
   (:meth:`Gns3Client.reconfigure`), sin reiniciar el backend.

Al arrancar, lo guardado tiene prioridad sobre las variables ``GNS3_*`` de
``.env``, que quedan como valor inicial (y para desarrollo).
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import PyMongoError

from app.core.secret_box import (
    EncryptedSecret,
    SecretBox,
    SecretDecryptionError,
    SecretKeyError,
    load_or_create_key,
)
from app.services.gns3_client import Gns3Client, Gns3Error, Gns3Settings

logger = logging.getLogger(__name__)

#: Identificador del documento en la colección ``settings``.
DOCUMENT_ID = "gns3"
#: Datos asociados del cifrado: la contraseña solo se descifra como tal.
PASSWORD_PURPOSE = b"escompack/gns3.password"
#: Versión de GNS3 con la que se probó ESCOMPack.
SUPPORTED_VERSION_PREFIX = "2.2."


class Gns3ConnectionError(Exception):
    """No se pudo cambiar la conexión con GNS3."""


class CredentialsRejectedError(Gns3ConnectionError):
    """GNS3 respondió 401: el usuario o la contraseña no son correctos."""


class NotGns3Error(Gns3ConnectionError):
    """En la URL responde un servicio que no es GNS3."""


class IncompatibleVersionError(Gns3ConnectionError):
    """GNS3 responde, pero no es la versión 2.2."""


class ConnectionStorageError(Gns3ConnectionError):
    """No se pudo guardar: falló MongoDB o la clave de cifrado."""


class ConnectionSource(StrEnum):
    """De dónde salieron los datos que se usan ahora."""

    SAVED = "saved"  # del formulario, guardados en MongoDB
    ENV = "env"  # de las variables GNS3_* (.env)


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    """Datos de la conexión que se pueden mostrar (nunca la contraseña).

    :ivar url: URL del servidor de GNS3.
    :ivar user: Usuario, o ``None`` si GNS3 no pide autenticación.
    :ivar password_set: Si hay una contraseña guardada.
    :ivar source: De dónde salieron los datos.
    :ivar updated_at: Cuándo se guardaron desde el formulario.
    :ivar notice: Aviso para el usuario, p. ej. si lo guardado no se pudo
        descifrar al arrancar.
    """

    url: str
    user: str | None
    password_set: bool
    source: ConnectionSource
    updated_at: datetime | None = None
    notice: str | None = None


@dataclass(frozen=True, slots=True)
class ConnectionCheck:
    """Resultado de probar la conexión al guardar.

    :ivar reachable: Si GNS3 respondió.
    :ivar version: Versión de GNS3, si respondió.
    :ivar message: Texto para el usuario.
    """

    reachable: bool
    version: str | None
    message: str


class Gns3ConnectionService:
    """Lee, prueba, guarda y aplica la conexión con GNS3.

    :param client: El cliente compartido por todos los servicios.
    :param collection: Colección ``settings`` de MongoDB.
    :param key_path: Archivo de la clave de AES-256-GCM.
    :param transport: Transporte HTTP de la prueba de conexión (pruebas).
    """

    def __init__(
        self,
        client: Gns3Client,
        collection: AsyncCollection,
        key_path: Path,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = client
        self._collection = collection
        self._key_path = key_path
        self._transport = transport
        self._box: SecretBox | None = None
        self._source = ConnectionSource.ENV
        self._updated_at: datetime | None = None
        self._notice: str | None = None
        self._lock = asyncio.Lock()

    def info(self) -> ConnectionInfo:
        """Los datos que se usan ahora, sin la contraseña."""
        settings = self._client.settings
        return ConnectionInfo(
            url=settings.url,
            user=settings.user,
            password_set=settings.password is not None,
            source=self._source,
            updated_at=self._updated_at,
            notice=self._notice,
        )

    async def load_saved(self) -> None:
        """Al arrancar, usa los datos guardados desde el formulario, si hay.

        Nunca impide arrancar: si MongoDB no responde o la contraseña no se
        puede descifrar (se perdió la clave), se quedan los de ``.env`` y
        :meth:`info` lo avisa.
        """
        try:
            document = await self._collection.find_one({"_id": DOCUMENT_ID})
        except PyMongoError as error:
            logger.warning("No se pudo leer la conexión guardada con GNS3: %s", error)
            self._notice = "No se pudieron leer los datos guardados; se usan los de .env."
            return
        if document is None:
            return
        try:
            password = await self._decrypt(document.get("password"))
        except (SecretKeyError, SecretDecryptionError) as error:
            logger.warning("No se pudo descifrar la contraseña de GNS3: %s", error)
            self._notice = (
                "La contraseña guardada no se pudo descifrar (¿se borró la clave "
                "de cifrado?). Vuelve a escribir los datos."
            )
            return
        self._client.reconfigure(
            _settings(document["url"], document.get("user"), password)
        )
        self._source = ConnectionSource.SAVED
        self._updated_at = document.get("updated_at")

    async def update(
        self, url: str, user: str | None, password: str | None
    ) -> tuple[ConnectionInfo, ConnectionCheck]:
        """Prueba, guarda y aplica una conexión nueva.

        :param url: URL del servidor (ya validada y sin ``/`` final).
        :param user: Usuario, o ``None`` si GNS3 no pide autenticación.
        :param password: Contraseña nueva; ``None`` conserva la actual.
        :returns: Los datos guardados y el resultado de la prueba.
        :raises CredentialsRejectedError: GNS3 rechazó usuario o contraseña.
        :raises NotGns3Error: En la URL responde otro servicio.
        :raises IncompatibleVersionError: No es GNS3 2.2.
        :raises ConnectionStorageError: No se pudo guardar.
        """
        async with self._lock:
            if password is None:
                current = self._client.settings.password
                password = current.get_secret_value() if current else None
            if not user:
                user, password = None, None
            settings = _settings(url, user, password)
            version = await self._probe(settings)
            updated_at = datetime.now(UTC)
            await self._save(url, user, password, updated_at)
            self._client.reconfigure(settings)
            self._source = ConnectionSource.SAVED
            self._updated_at = updated_at
            self._notice = None
        if version is None:
            check = ConnectionCheck(
                reachable=False,
                version=None,
                message=(
                    "Se guardaron los datos, pero GNS3 no respondió en esa URL. "
                    "Abre GNS3 y pulsa «Reintentar»."
                ),
            )
        else:
            check = ConnectionCheck(True, version, f"Conectado a GNS3 {version}.")
        return self.info(), check

    async def _probe(self, settings: Gns3Settings) -> str | None:
        """Pide la versión con ``settings``; ``None`` si GNS3 no responde."""
        async with Gns3Client(settings, transport=self._transport) as probe:
            try:
                version = await probe.get_version()
            except Gns3Error as error:
                if error.status_code is None:
                    return None
                if error.status_code == 401:
                    raise CredentialsRejectedError(
                        "GNS3 rechazó el usuario o la contraseña. Están en "
                        "%APPDATA%\\GNS3\\2.2\\gns3_server.ini, sección [Server] "
                        "(user y password)."
                    ) from error
                raise NotGns3Error(
                    f"En {settings.url} responde otro servicio, no GNS3 "
                    f"(código {error.status_code})."
                ) from error
            except (ValueError, KeyError, TypeError) as error:
                raise NotGns3Error(
                    f"En {settings.url} responde otro servicio, no GNS3."
                ) from error
        if not str(version).startswith(SUPPORTED_VERSION_PREFIX):
            raise IncompatibleVersionError(
                f"ESCOMPack funciona con GNS3 2.2 y en esa URL está la versión {version}."
            )
        return str(version)

    async def _save(
        self, url: str, user: str | None, password: str | None, updated_at: datetime
    ) -> None:
        try:
            encrypted = None
            if password is not None:
                secret = (await self._secret_box()).encrypt(password, PASSWORD_PURPOSE)
                encrypted = {"nonce": secret.nonce, "ciphertext": secret.ciphertext}
            await self._collection.replace_one(
                {"_id": DOCUMENT_ID},
                {"url": url, "user": user, "password": encrypted, "updated_at": updated_at},
                upsert=True,
            )
        except SecretKeyError as error:
            raise ConnectionStorageError(str(error)) from error
        except PyMongoError as error:
            logger.warning("No se pudo guardar la conexión con GNS3: %s", error)
            raise ConnectionStorageError(
                "No se pudieron guardar los datos: MongoDB no respondió."
            ) from error

    async def _decrypt(self, stored: dict[str, Any] | None) -> str | None:
        if stored is None:
            return None
        secret = EncryptedSecret(bytes(stored["nonce"]), bytes(stored["ciphertext"]))
        return (await self._secret_box()).decrypt(secret, PASSWORD_PURPOSE)

    async def _secret_box(self) -> SecretBox:
        """La caja de cifrado; la clave se lee (o crea) la primera vez."""
        if self._box is None:
            key = await asyncio.to_thread(load_or_create_key, self._key_path)
            self._box = SecretBox(key)
        return self._box


def _settings(url: str, user: str | None, password: str | None) -> Gns3Settings:
    """Configuración con estos datos; lo demás sale de ``.env`` o su defecto."""
    return Gns3Settings(
        url=url,
        user=user,
        password=SecretStr(password) if password is not None else None,
    )
