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
"""

import math

from .model import Topology

#: Distancia ideal entre dos equipos enlazados, en píxeles de GNS3.
EDGE_LENGTH = 170.0
ITERATIONS = 300
GRAVITY = 0.02
#: Desplazamiento mínimo de un equipo sobre otro, para no dividir entre cero.
EPSILON = 0.01


def place(topology: Topology) -> None:
    """Asigna ``x`` e ``y`` a cada equipo de la topología."""
    names = list(topology.devices)
    count = len(names)
    if count == 0:
        return
    if count == 1:
        device = topology.devices[names[0]]
        device.x = device.y = 0
        return

    index = {name: position for position, name in enumerate(names)}
    edges = {
        tuple(sorted((index[link.a.device], index[link.b.device])))
        for link in topology.links
    }
    positions = _initial_circle(count)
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
            moves[i][0] -= GRAVITY * k * x / EDGE_LENGTH
            moves[i][1] -= GRAVITY * k * y / EDGE_LENGTH
            length = math.hypot(*moves[i]) or EPSILON
            step = min(length, temperature)
            positions[i] = (x + moves[i][0] / length * step, y + moves[i][1] / length * step)
        temperature = max(temperature - cooling, 1.0)

    center_x = sum(x for x, _ in positions) / count
    center_y = sum(y for _, y in positions) / count
    for name, (x, y) in zip(names, positions, strict=True):
        device = topology.devices[name]
        device.x, device.y = round(x - center_x), round(y - center_y)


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
