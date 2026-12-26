"""Constructor de topologías: un lenguaje descriptivo para redes de GNS3.

El alumno escribe la topología como texto; :func:`analyze` la lee
(:mod:`.parser`), la valida (:mod:`.validator`), acomoda los equipos
(:mod:`.layout`) y, si no hay errores, genera la configuración de cada uno
(:mod:`.configs`). Especificación: ``docs/technical_documentation/topology_module.md``.
"""

from .catalog import CATALOG, DeviceKind, DeviceSpec, PortSpec
from .configs import generate
from .layout import place
from .model import Analysis, Issue, Severity, Topology
from .parser import parse
from .validator import DEFAULT_MAX_ROUTERS, validate

__all__ = [
    "CATALOG",
    "DEFAULT_MAX_ROUTERS",
    "Analysis",
    "DeviceKind",
    "DeviceSpec",
    "Issue",
    "PortSpec",
    "Severity",
    "Topology",
    "analyze",
]


def analyze(text: str, max_routers: int = DEFAULT_MAX_ROUTERS) -> Analysis:
    """Analiza el texto de una topología de punta a punta.

    :param text: El texto que escribió el alumno.
    :param max_routers: Routers que admite una topología.
    :returns: La topología resuelta (con posiciones y, si no hay errores,
        configuraciones) y sus problemas.
    """
    analysis = validate(parse(text), max_routers)
    place(analysis.topology)
    if analysis.ok:
        generate(analysis.topology)
    return analysis
