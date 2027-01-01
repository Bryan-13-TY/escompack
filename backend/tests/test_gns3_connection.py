"""Pruebas de la conexión con GNS3 configurable: cifrado, servicio y API."""

import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr, ValidationError
from pymongo.errors import ServerSelectionTimeoutError

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.topology import router_topology
from app.core.secret_box import (
    KEY_BYTES,
    SecretBox,
    SecretDecryptionError,
    SecretKeyError,
    load_or_create_key,
)
from app.schemas.gns3_connection import Gns3ConnectionUpdate
from app.services.gns3_client import Gns3Client, Gns3Error, Gns3Settings
from app.services.gns3_connection import (
    PASSWORD_PURPOSE,
    ConnectionSource,
    ConnectionStorageError,
    CredentialsRejectedError,
    Gns3ConnectionService,
    IncompatibleVersionError,
    NotGns3Error,
)

pytestmark = pytest.mark.anyio

Handler = Callable[[httpx.Request], httpx.Response]


class FakeCollection:
    """Colección de MongoDB en memoria, con lo que usa el servicio."""

    def __init__(self, fail: bool = False) -> None:
        self.documents: dict[str, dict[str, Any]] = {}
        self.fail = fail

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        if self.fail:
            raise ServerSelectionTimeoutError("sin MongoDB")
        document = self.documents.get(query["_id"])
        return None if document is None else {"_id": query["_id"], **document}

    async def replace_one(
        self, query: dict[str, Any], document: dict[str, Any], upsert: bool = False
    ) -> None:
        if self.fail:
            raise ServerSelectionTimeoutError("sin MongoDB")
        assert upsert
        self.documents[query["_id"]] = dict(document)


def _gns3(version: str = "2.2.63", status: int = 200) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/version"
        if status != 200:
            return httpx.Response(status)
        return httpx.Response(200, json={"version": version, "local": True})

    return handler


def _unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("conexión rechazada", request=request)


def _service(
    tmp_path: Path, handler: Handler, collection: FakeCollection | None = None
) -> tuple[Gns3ConnectionService, Gns3Client, FakeCollection]:
    client = Gns3Client(
        Gns3Settings(url="http://env:3080", user="envuser", password=SecretStr("envpass"))
    )
    collection = collection or FakeCollection()
    service = Gns3ConnectionService(
        client, collection, tmp_path / "keys" / "secret.key", httpx.MockTransport(handler)
    )
    return service, client, collection


# --- Cifrado ----------------------------------------------------------------

def test_key_is_created_once_with_private_permissions(tmp_path: Path) -> None:
    path = tmp_path / "keys" / "secret.key"
    key = load_or_create_key(path)

    assert len(key) == KEY_BYTES
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert load_or_create_key(path) == key


def test_key_with_wrong_size_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "secret.key"
    path.write_bytes(b"corta")
    with pytest.raises(SecretKeyError, match="5 bytes"):
        load_or_create_key(path)


def test_encrypt_round_trip_uses_fresh_nonce(tmp_path: Path) -> None:
    box = SecretBox(load_or_create_key(tmp_path / "k"))
    first = box.encrypt("clave", b"p")
    second = box.encrypt("clave", b"p")

    assert first.nonce != second.nonce
    assert first.ciphertext != second.ciphertext
    assert b"clave" not in first.ciphertext
    assert box.decrypt(first, b"p") == "clave"


def test_decrypt_detects_tampering_purpose_and_other_key(tmp_path: Path) -> None:
    box = SecretBox(load_or_create_key(tmp_path / "k1"))
    other = SecretBox(load_or_create_key(tmp_path / "k2"))
    secret = box.encrypt("clave", b"p")
    tampered = type(secret)(secret.nonce, bytes([secret.ciphertext[0] ^ 1]) + secret.ciphertext[1:])

    for action in (
        lambda: box.decrypt(tampered, b"p"),
        lambda: box.decrypt(secret, b"otro"),
        lambda: other.decrypt(secret, b"p"),
    ):
        with pytest.raises(SecretDecryptionError):
            action()


# --- Esquema ---------------------------------------------------------------

@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://host.docker.internal:3080", "http://host.docker.internal:3080"),
        (" http://localhost:3080/ ", "http://localhost:3080"),
        ("https://gns3.lab", "https://gns3.lab"),
    ],
)
def test_url_is_normalized(raw: str, expected: str) -> None:
    assert Gns3ConnectionUpdate(url=raw).url == expected


@pytest.mark.parametrize("raw", ["localhost:3080", "ftp://x:21", "http://x:3080/v2", "nada"])
def test_bad_url_is_rejected(raw: str) -> None:
    with pytest.raises(ValidationError):
        Gns3ConnectionUpdate(url=raw)


# --- Servicio -----------------------------------------------------------------

async def test_info_starts_with_env_and_never_has_password(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, _gns3())
    info = service.info()

    assert (info.url, info.user, info.password_set) == ("http://env:3080", "envuser", True)
    assert info.source is ConnectionSource.ENV
    assert "envpass" not in repr(info)


async def test_update_saves_encrypted_and_reconfigures(tmp_path: Path) -> None:
    service, client, collection = _service(tmp_path, _gns3())
    info, check = await service.update("http://gns3:3080", "admin", "s3creta")

    assert check.reachable and check.version == "2.2.63"
    assert info.source is ConnectionSource.SAVED
    assert client.settings.url == "http://gns3:3080"
    assert client.settings.password.get_secret_value() == "s3creta"
    stored = collection.documents["gns3"]
    assert stored["url"] == "http://gns3:3080" and stored["user"] == "admin"
    assert b"s3creta" not in stored["password"]["ciphertext"]
    assert "s3creta" not in repr(stored)


async def test_probe_sends_the_new_credentials(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"version": "2.2.63"})

    service, _, _ = _service(tmp_path, handler)
    await service.update("http://gns3:3080", "admin", "s3creta")

    assert str(seen[0].url) == "http://gns3:3080/v2/version"
    assert seen[0].headers["authorization"] == httpx.BasicAuth("admin", "s3creta")._auth_header


@pytest.mark.parametrize(
    ("handler", "error", "fragment"),
    [
        (_gns3(status=401), CredentialsRejectedError, "rechazó el usuario"),
        (_gns3(status=403), NotGns3Error, "código 403"),
        (lambda request: httpx.Response(200, text="<html>"), NotGns3Error, "otro servicio"),
        (_gns3(version="3.0.2"), IncompatibleVersionError, "versión 3.0.2"),
    ],
)
async def test_rejected_connection_is_not_saved(
    tmp_path: Path, handler: Handler, error: type[Exception], fragment: str
) -> None:
    service, client, collection = _service(tmp_path, handler)

    with pytest.raises(error, match=fragment):
        await service.update("http://gns3:3080", "admin", "mala")

    assert collection.documents == {}
    assert client.settings.url == "http://env:3080"


async def test_unreachable_gns3_is_saved_with_warning(tmp_path: Path) -> None:
    service, client, collection = _service(tmp_path, _unreachable)
    info, check = await service.update("http://apagado:3080", "admin", "s3creta")

    assert not check.reachable and check.version is None
    assert "no respondió" in check.message
    assert "gns3" in collection.documents
    assert client.settings.url == info.url == "http://apagado:3080"


async def test_missing_password_keeps_the_current_one(tmp_path: Path) -> None:
    service, client, _ = _service(tmp_path, _gns3())
    await service.update("http://gns3:3080", "otro", None)

    assert client.settings.user == "otro"
    assert client.settings.password.get_secret_value() == "envpass"


async def test_empty_user_means_no_authentication(tmp_path: Path) -> None:
    service, client, collection = _service(tmp_path, _gns3())
    info, _ = await service.update("http://gns3:3080", None, "ignorada")

    assert client.settings.user is None and client.settings.password is None
    assert not info.password_set
    assert collection.documents["gns3"]["password"] is None


async def test_storage_failure_is_reported_and_keeps_client(tmp_path: Path) -> None:
    service, client, _ = _service(tmp_path, _gns3(), FakeCollection(fail=True))

    with pytest.raises(ConnectionStorageError, match="MongoDB"):
        await service.update("http://gns3:3080", "admin", "s3creta")
    assert client.settings.url == "http://env:3080"


async def test_saved_connection_is_loaded_at_startup(tmp_path: Path) -> None:
    first, _, collection = _service(tmp_path, _gns3())
    await first.update("http://gns3:3080", "admin", "s3creta")

    second, client, _ = _service(tmp_path, _gns3(), collection)
    await second.load_saved()

    assert second.info().source is ConnectionSource.SAVED
    assert client.settings.url == "http://gns3:3080"
    assert client.settings.password.get_secret_value() == "s3creta"


async def test_lost_key_keeps_env_and_warns(tmp_path: Path) -> None:
    first, _, collection = _service(tmp_path, _gns3())
    await first.update("http://gns3:3080", "admin", "s3creta")
    (tmp_path / "keys" / "secret.key").unlink()  # se perdió el volumen

    second, client, _ = _service(tmp_path, _gns3(), collection)
    await second.load_saved()

    assert client.settings.url == "http://env:3080"
    assert "no se pudo descifrar" in (second.info().notice or "")


async def test_mongo_down_at_startup_keeps_env(tmp_path: Path) -> None:
    service, client, _ = _service(tmp_path, _gns3(), FakeCollection(fail=True))
    await service.load_saved()

    assert client.settings.url == "http://env:3080"
    assert service.info().notice is not None


def test_password_purpose_is_specific() -> None:
    assert PASSWORD_PURPOSE == b"escompack/gns3.password"


async def test_reconfigure_keeps_old_client_until_close() -> None:
    client = Gns3Client(Gns3Settings(url="http://a:1"))
    old = client._client
    client.reconfigure(Gns3Settings(url="http://b:2"))

    assert not old.is_closed
    await client.aclose()
    assert old.is_closed and client._client.is_closed


# --- API -----------------------------------------------------------------------

def _api(service: Gns3ConnectionService) -> httpx.AsyncClient:
    app = FastAPI()
    app.state.gns3_connection = service
    app.include_router(router_topology)
    register_error_handlers(app)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_api_get_never_returns_password(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, _gns3())
    async with _api(service) as api:
        response = await api.get("/api/gns3/connection")

    assert response.status_code == 200
    body = response.json()
    assert body["password_set"] is True and body["source"] == "env"
    assert "envpass" not in response.text and "password" not in body


async def test_api_put_saves_and_reports_check(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, _gns3())
    async with _api(service) as api:
        response = await api.put(
            "/api/gns3/connection",
            json={"url": "http://gns3:3080/", "user": "admin", "password": "s3creta"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["check"] == {"reachable": True, "version": "2.2.63", "message": "Conectado a GNS3 2.2.63."}
    assert body["connection"]["url"] == "http://gns3:3080"
    assert "s3creta" not in response.text


async def test_api_put_rejected_credentials_is_422(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, _gns3(status=401))
    async with _api(service) as api:
        response = await api.put(
            "/api/gns3/connection", json={"url": "http://gns3:3080", "user": "a", "password": "b"}
        )

    assert response.status_code == 422
    assert "rechazó el usuario" in response.json()["detail"]


class _RejectingTopology:
    """Servicio de topologías cuyo GNS3 responde con ``status_code``."""

    def __init__(self, status_code: int | None) -> None:
        self.status_code = status_code

    async def status(self) -> None:
        raise Gns3Error("fallo", status_code=self.status_code)


@pytest.mark.parametrize(
    ("status_code", "fragment"),
    [(401, "rechazó el usuario o la contraseña"), (None, "Comprueba que esté abierto")],
)
async def test_status_explains_rejected_credentials(
    status_code: int | None, fragment: str
) -> None:
    app = FastAPI()
    app.state.topology_service = _RejectingTopology(status_code)
    app.include_router(router_topology)
    register_error_handlers(app)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        response = await api.get("/api/gns3/status")

    assert response.status_code == 502
    assert fragment in response.json()["detail"]


def test_default_url_reaches_gns3_from_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GNS3_URL", raising=False)
    settings = Gns3Settings(_env_file=None)

    assert settings.url == "http://host.docker.internal:3080"
    assert settings.user is None and settings.password is None
