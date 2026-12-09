from math import hypot

from builtin_interfaces.msg import Time
import pytest
from visualization_msgs.msg import Marker

from fabrication_visualizer.fabrication_visualizer_node import scene_markers
from fabrication_visualizer.scene import (
    FRAME_ID,
    HEIGHT,
    LAYERS,
    OUTLINE,
    RADIUS,
    SCAN_POINTS,
    SEGMENTS,
    TOOLPATH,
    State,
    scene_for,
)


def test_geometry_is_a_layered_cylinder_with_a_synthetic_outer_surface():
    assert len(TOOLPATH) == LAYERS * (SEGMENTS + 1)
    assert len({z for _, _, z in TOOLPATH}) == LAYERS
    assert all(hypot(x, y) == pytest.approx(RADIUS) for x, y, _ in TOOLPATH)
    assert len(OUTLINE) % 2 == 0
    assert len(SCAN_POINTS) == 18 * SEGMENTS
    assert all(
        RADIUS < hypot(x, y) < RADIUS + 0.012 and 0 < z < HEIGHT
        for x, y, z in SCAN_POINTS
    )


@pytest.mark.parametrize(
    ('state', 'progress', 'print_fraction', 'scan_fraction'),
    [
        (State.READY, 1.0, 0.0, 0.0),
        (State.PRINTING, 0.25, 0.5, 0.0),
        (State.PRINTING, 0.9, 1.0, 0.0),
        (State.PRINTED, 0.1, 1.0, 0.0),
        (State.SCANNING, 0.25, 1.0, 0.0),
        (State.SCANNING, 0.75, 1.0, 0.5),
        (State.SCANNED, 0.5, 1.0, 1.0),
        (State.COMPLETE, 0.0, 1.0, 1.0),
    ],
)
def test_state_gates_geometry_when_progress_messages_are_early_or_late(
    state, progress, print_fraction, scan_fraction,
):
    scene = scene_for(state, progress)
    assert len(scene.printed) == int(len(TOOLPATH) * print_fraction)
    assert len(scene.scanned) == int(len(SCAN_POINTS) * scan_fraction)
    assert (scene.nozzle is not None) == (state is State.PRINTING)
    assert (scene.scanner is not None) == (state is State.SCANNING)


def test_marker_arrays_share_the_frame_and_retain_both_outputs_at_completion():
    stamp = Time(sec=32)
    printing = scene_markers(State.PRINTING, 0.25, stamp).markers
    scanning = scene_markers(State.SCANNING, 0.75, stamp).markers
    finish = scene_markers(State.COMPLETE, 1.0, stamp).markers

    assert all(m.header.frame_id == FRAME_ID and m.header.stamp == stamp
               for m in printing + scanning + finish)
    assert len({(m.ns, m.id) for m in finish}) == len(finish)
    assert printing[3].action == Marker.ADD and scanning[3].action == Marker.DELETE
    assert scanning[5].action == Marker.ADD and finish[5].action == Marker.DELETE
    assert len(finish[2].points) == len(TOOLPATH)
    assert finish[4].type == Marker.POINTS and len(finish[4].points) == len(SCAN_POINTS)
    assert finish[6].text == 'WORK DONE'
    assert finish[8].text == 'SIMULATED PRINT / SYNTHETIC SCAN'
    assert all(0.0 < marker.scale.x < marker.scale.z for marker in finish[6:])
