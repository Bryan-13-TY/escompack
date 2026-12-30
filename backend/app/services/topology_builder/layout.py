"""Disposición automática de los equipos en el lienzo.

Usa el algoritmo **dirigido por fuerzas de Fruchterman-Reingold** (1991): los
equipos se repelen como cargas eléctricas (fuerza k²/d) y los enlaces los
atraen como resortes (fuerza d²/k). Una temperatura que baja en cada vuelta
limita cuánto se mueve un equipo, para que el dibujo se asiente. Se agrega
una gravedad débil hacia el centro para que las partes sueltas no se alejen.

Es **determinista**: empieza con los equipos en círculo, en el orden en que
se declararon, y no usa números aleatorios. El mismo texto da siempre el
mismo dibujo, y las coordenadas sirven igual para la vista previa y para
GNS3 (píxeles, con el origen en el centro del lienzo).

**Equipos fijos:** los que el alumno acomodó a mano (``fixed``) no se
mueven: siguen repeliendo y atrayendo a los demás, pero no reciben fuerza.
Los libres empiezan en un círculo alrededor del centro de los fijos y la
gravedad los lleva hacia ese centro. Con algún equipo fijo no se recentra
el dibujo, para que los fijos queden exactamente donde se dejaron.
"""

import math
from collections.abc import Mapping

from .model import Topology

#: Distancia ideal entre dos equipos enlazados, en píxeles de GNS3.
EDGE_LENGTH = 170.0
ITERATIONS = 300
GRAVITY = 0.02
#: Desplazamiento mínimo de un equipo sobre otro, para no dividir entre cero.
EPSILON = 0.01


def place(topology: Topology, fixed: Mapping[str, tuple[int, int]] | None = None) -> None:
    """Asigna ``x`` e ``y`` a cada equipo de la topología.

    :param topology: La topología; se modifican sus equipos.
    :param fixed: Posición de los equipos que no se mueven, por nombre. Los
        nombres que no están en la topología se ignoran.
    """
    names = list(topology.devices)
    count = len(names)
    pinned = {index: fixed[name] for index, name in enumerate(names) if fixed and name in fixed}
    if count == 0:
        return
    if len(pinned) == count or (count == 1 and not pinned):
        for index, name in enumerate(names):
            device = topology.devices[name]
            device.x, device.y = pinned.get(index, (0, 0))
        return

    index = {name: position for position, name in enumerate(names)}
    edges = {
        tuple(sorted((index[link.a.device], index[link.b.device])))
        for link in topology.links
    }
    center = _center(list(pinned.values())) if pinned else (0.0, 0.0)
    positions = [
        pinned.get(i, (x + center[0], y + center[1]))
        for i, (x, y) in enumerate(_initial_circle(count))
    ]
    k = EDGE_LENGTH
    temperature = EDGE_LENGTH
    cooling = temperature / ITERATIONS

    for _ in range(ITERATIONS):
        moves = [[0.0, 0.0] for _ in range(count)]
        for i in range(count):
            for j in range(i + 1, count):
                dx, dy, distance = _delta(positions, i, j)
                force = k * k / distance
                _push(moves, i, j, dx / distance * force, dy / distance * force)
        for i, j in edges:
            dx, dy, distance = _delta(positions, i, j)
            force = distance * distance / k
            _push(moves, i, j, -dx / distance * force, -dy / distance * force)
        for i, (x, y) in enumerate(positions):
            if i in pinned:
                continue
            moves[i][0] -= GRAVITY * k * (x - center[0]) / EDGE_LENGTH
            moves[i][1] -= GRAVITY * k * (y - center[1]) / EDGE_LENGTH
            length = math.hypot(*moves[i]) or EPSILON
            step = min(length, temperature)
            positions[i] = (x + moves[i][0] / length * step, y + moves[i][1] / length * step)
        temperature = max(temperature - cooling, 1.0)

    shift = (0.0, 0.0) if pinned else _center(positions)
    for i, (name, (x, y)) in enumerate(zip(names, positions, strict=True)):
        device = topology.devices[name]
        device.x, device.y = pinned.get(i) or (round(x - shift[0]), round(y - shift[1]))


def _center(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Centroide de unos puntos."""
    return (
        sum(x for x, _ in points) / len(points),
        sum(y for _, y in points) / len(points),
    )


def _initial_circle(count: int) -> list[tuple[float, float]]:
    radius = EDGE_LENGTH * count / (2 * math.pi) + EDGE_LENGTH / 2
    return [
        (radius * math.cos(2 * math.pi * n / count), radius * math.sin(2 * math.pi * n / count))
        for n in range(count)
    ]


def _delta(positions: list[tuple[float, float]], i: int, j: int) -> tuple[float, float, float]:
    dx = positions[i][0] - positions[j][0]
    dy = positions[i][1] - positions[j][1]
    return dx, dy, max(math.hypot(dx, dy), EPSILON)


def _push(moves: list[list[float]], i: int, j: int, fx: float, fy: float) -> None:
    """Aplica una fuerza a ``i`` y la opuesta a ``j``."""
    moves[i][0] += fx
    moves[i][1] += fy
    moves[j][0] -= fx
    moves[j][1] -= fy
