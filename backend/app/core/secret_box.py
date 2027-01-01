"""Cifrado de secretos guardados en MongoDB con AES-256-GCM.

AES-256-GCM (*Galois/Counter Mode*, NIST SP 800-38D) es un cifrado
autenticado (AEAD): además de ocultar el texto, detecta cualquier cambio en
el texto cifrado o en los datos asociados. Se usa así:

- **Clave:** 32 bytes aleatorios, generados la primera vez y guardados en un
  archivo con permisos ``0600`` dentro de un volumen de Docker (nunca en
  MongoDB ni en el repositorio). Sin ese archivo, lo guardado no se puede
  descifrar.
- **Nonce:** 12 bytes (96 bits) aleatorios en **cada** cifrado, guardados
  junto al texto cifrado. Con GCM, repetir un nonce con la misma clave
  rompe la seguridad; por eso nunca se reutiliza.
- **Datos asociados (AAD):** una etiqueta que dice para qué es el secreto
  (p. ej. ``b"gns3.password"``). No se cifra, pero se autentica: un texto
  cifrado copiado a otro campo no se descifra.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_BYTES = 32  # AES-256
NONCE_BYTES = 12  # 96 bits, el tamaño recomendado para GCM


class SecretKeyError(Exception):
    """No se pudo leer ni crear la clave de cifrado."""


class SecretDecryptionError(Exception):
    """El secreto no se pudo descifrar: otra clave, o datos alterados."""


@dataclass(frozen=True, slots=True)
class EncryptedSecret:
    """Un secreto cifrado, listo para guardarse.

    :ivar nonce: Los 12 bytes aleatorios de este cifrado.
    :ivar ciphertext: Texto cifrado seguido de la etiqueta de 16 bytes.
    """

    nonce: bytes
    ciphertext: bytes


def load_or_create_key(path: Path) -> bytes:
    """Lee la clave de ``path`` o, si no existe, la crea.

    La creación usa ``O_CREAT | O_EXCL`` para que dos procesos no escriban
    claves distintas: si otro la creó primero, se lee la suya.

    :param path: Archivo de la clave (en el volumen de Docker).
    :returns: Los 32 bytes de la clave.
    :raises SecretKeyError: No se puede leer ni escribir, o mide otra cosa.
    """
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            key = path.read_bytes()
        else:
            key = AESGCM.generate_key(bit_length=KEY_BYTES * 8)
            with os.fdopen(fd, "wb") as file:
                file.write(key)
    except OSError as error:
        raise SecretKeyError(
            f"No se pudo leer ni crear la clave de cifrado en {path}: {error}"
        ) from error
    if len(key) != KEY_BYTES:
        raise SecretKeyError(
            f"La clave de cifrado de {path} mide {len(key)} bytes, no {KEY_BYTES}."
        )
    return key


class SecretBox:
    """Cifra y descifra secretos cortos con AES-256-GCM.

    :param key: Clave de 32 bytes (ver :func:`load_or_create_key`).
    """

    def __init__(self, key: bytes) -> None:
        self._aead = AESGCM(key)

    def encrypt(self, plaintext: str, purpose: bytes) -> EncryptedSecret:
        """Cifra ``plaintext`` con un nonce nuevo.

        :param plaintext: El secreto, como texto.
        :param purpose: Datos asociados: para qué es el secreto.
        :returns: Nonce y texto cifrado.
        """
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = self._aead.encrypt(nonce, plaintext.encode("utf-8"), purpose)
        return EncryptedSecret(nonce, ciphertext)

    def decrypt(self, secret: EncryptedSecret, purpose: bytes) -> str:
        """Descifra un secreto y comprueba su etiqueta.

        :param secret: Lo que devolvió :meth:`encrypt`.
        :param purpose: Los mismos datos asociados del cifrado.
        :returns: El texto original.
        :raises SecretDecryptionError: La clave es otra, se cambió el
            propósito o los datos fueron alterados.
        """
        try:
            plaintext = self._aead.decrypt(secret.nonce, secret.ciphertext, purpose)
        except InvalidTag as error:
            raise SecretDecryptionError(
                "No se pudo descifrar el secreto: la clave cambió o los datos "
                "fueron alterados."
            ) from error
        return plaintext.decode("utf-8")
