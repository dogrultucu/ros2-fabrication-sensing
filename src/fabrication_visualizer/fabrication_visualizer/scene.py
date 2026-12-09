"""Cylinder geometry and phase-dependent visibility in metres."""

from dataclasses import dataclass
from enum import IntEnum
from math import cos, sin, tau


FRAME_ID = 'fabrication_demo'
RADIUS = 0.105
LAYER_HEIGHT = 0.012
LAYERS = 14
SEGMENTS = 48
HEIGHT = LAYERS * LAYER_HEIGHT
Point3D = tuple[float, float, float]


class State(IntEnum):
    READY = 0
    PRINTING = 1
    PRINTED = 2
    SCANNING = 3
    SCANNED = 4
    COMPLETE = 5


def ring(z: float) -> tuple[Point3D, ...]:
    return tuple(
        (RADIUS * cos(tau * index / SEGMENTS), RADIUS * sin(tau * index / SEGMENTS), z)
        for index in range(SEGMENTS + 1)
    )


def nominal_outline() -> tuple[Point3D, ...]:
    bottom, top = ring(0.0), ring(HEIGHT)
    segments = (
        *zip(bottom, bottom[1:]), *zip(top, top[1:]),
        *((bottom[i], top[i]) for i in range(0, SEGMENTS, SEGMENTS // 4)),
    )
    return tuple(point for segment in segments for point in segment)


def synthetic_scan() -> tuple[Point3D, ...]:
    points = []
    for level in range(18):
        z = HEIGHT * (level + 0.5) / 18
        for index in range(SEGMENTS):
            angle = tau * (index + 0.5 * (level % 2)) / SEGMENTS
            radius = RADIUS + 0.009 + 0.0015 * sin(3 * angle + level * 0.6)
            points.append((radius * cos(angle), radius * sin(angle), z))
    return tuple(points)


TOOLPATH = tuple(
    point for layer in range(LAYERS) for point in ring((layer + 0.5) * LAYER_HEIGHT)
)
OUTLINE = nominal_outline()
SCAN_POINTS = synthetic_scan()


@dataclass(frozen=True)
class Scene:
    printed: tuple[Point3D, ...]
    scanned: tuple[Point3D, ...]
    nozzle: Point3D | None
    scanner: Point3D | None
    print_fraction: float
    scan_fraction: float


def scene_for(state: State, progress: float) -> Scene:
    """Interpret one progress value in the current authoritative state."""
    print_fraction = float(state >= State.PRINTED)
    scan_fraction = float(state >= State.SCANNED)
    if state is State.PRINTING:
        print_fraction = max(0.0, min(1.0, 2 * progress))
    elif state is State.SCANNING:
        scan_fraction = max(0.0, min(1.0, 2 * progress - 1))

    printed = TOOLPATH[:int(len(TOOLPATH) * print_fraction)]
    scanned = SCAN_POINTS[:int(len(SCAN_POINTS) * scan_fraction)]
    nozzle = (printed or TOOLPATH[:1])[-1] if state is State.PRINTING else None
    scanner = (scanned or SCAN_POINTS[:1])[-1] if state is State.SCANNING else None
    return Scene(printed, scanned, nozzle, scanner, print_fraction, scan_fraction)
