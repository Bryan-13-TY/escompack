"""Imagen de IOS del router c7200 que la aplicación ofrece para descargar.

GNS3 no trae el router c7200: hay que crear su plantilla con una imagen de
IOS. Para que el alumno no tenga que buscarla, quien instala ESCOMPack
puede dejar esa imagen en la carpeta ``descargas`` del backend
(:attr:`~app.core.config.AppSettings.router_image_dir`) y la vista de
topologías la ofrece en un botón.

La imagen es software de Cisco: **no se versiona** (la carpeta está en
``.gitignore``) y solo viaja en el paquete de instalación local, que la
agrega a propósito. Si la carpeta no tiene imagen, el botón se deshabilita.
"""

from dataclasses import dataclass
from pathlib import Path

#: Las imágenes del c7200 se llaman así (p. ej.
#: ``c7200-adventerprisek9-mz.124-24.T5.image``).
IMAGE_PREFIX = "c7200"


@dataclass(frozen=True, slots=True)
class RouterImage:
    """Archivo de la imagen en el disco.

    :ivar path: Ruta del archivo.
    :ivar size: Tamaño en bytes.
    """

    path: Path
    size: int

    @property
    def filename(self) -> str:
        """Nombre del archivo, el mismo con el que se descarga."""
        return self.path.name


def find_router_image(directory: Path) -> RouterImage | None:
    """Busca la imagen del c7200 en una carpeta.

    Toma el primer archivo, en orden alfabético, cuyo nombre empieza con
    ``c7200`` (sin distinguir mayúsculas). Los archivos ocultos se ignoran.
    Lee el disco: llámese con ``asyncio.to_thread`` desde código asíncrono.

    :param directory: Carpeta donde se busca; puede no existir.
    :returns: La imagen, o ``None`` si no hay ninguna.
    """
    if not directory.is_dir():
        return None
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.name.lower().startswith(IMAGE_PREFIX):
            return RouterImage(path, path.stat().st_size)
    return None
