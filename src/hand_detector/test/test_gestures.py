from math import cos, radians, sin

import pytest

from hand_detector.gestures import (
    Gesture,
    classify,
    classify_angles,
    finger_angles,
    image_finger_angles,
    joint_angle,
)


def hand(angles):
    """Construct four finger chains with specific PIP angles, in index order."""
    points = [(0.0, 0.0, 0.0)] * 21
    for finger, angle in enumerate(angles):
        mcp = 5 + 4 * finger
        bend = radians(angle)
        points[mcp:mcp + 3] = [
            (finger, 1.0, 0.0),
            (finger, 0.0, 0.0),
            (finger, cos(bend), sin(bend)),
        ]
    return points


@pytest.mark.parametrize(
    ('angles', 'expected'),
    [
        ((175, 175, 175, 175), Gesture.OPEN_HAND),
        ((90, 90, 90, 90), Gesture.CLOSED_FIST),
        ((175, 90, 90, 175), Gesture.ROCK_SIGN),
        ((175, 175, 90, 90), Gesture.UNKNOWN),
        ((175, 90, 130, 175), Gesture.UNKNOWN),
        ((161, 161, 161, 161), Gesture.OPEN_HAND),
        ((159, 161, 161, 161), Gesture.UNKNOWN),
        ((109, 109, 109, 109), Gesture.CLOSED_FIST),
        ((111, 109, 109, 109), Gesture.UNKNOWN),
    ],
)
def test_finger_patterns_and_threshold_neighborhoods(angles, expected):
    assert classify(hand(angles)) is expected


def test_no_detection_is_different_from_incomplete_landmarks():
    assert classify(None) is Gesture.NO_HAND
    assert classify([]) is Gesture.UNKNOWN


def test_degenerate_or_nonfinite_finger_is_unknown():
    points = hand((175, 175, 175, 175))
    points[7] = points[6]
    assert classify(points) is Gesture.UNKNOWN
    points[7] = (float('nan'), 0.0, 1.0)
    assert classify(points) is Gesture.UNKNOWN


def test_rock_sign_is_unchanged_by_pose_reflection_and_thumb_position():
    points = hand((175, 90, 90, 175))
    points[1:5] = [(12, 3, 5), (11, 2, 4), (10, 1, 3), (9, 0, 2)]
    transformed = [(2 * z + 4, -2 * x + 3, -2 * y + 5) for x, y, z in points]
    assert classify(transformed) is Gesture.ROCK_SIGN


def test_joint_angle_uses_the_middle_point_as_the_vertex():
    assert joint_angle((1, 0, 0), (0, 0, 0), (0, 0, 1)) == pytest.approx(90)


@pytest.mark.parametrize(
    ('world', 'image'),
    [
        ((164.5, 153.8, 160.3, 175.7), (174.3, 171.4, 179.1, 169.7)),
        ((169.8, 143.3, 156.7, 157.5), (174.1, 174.0, 177.5, 174.6)),
    ],
)
def test_frontal_open_hand_can_be_corroborated_by_scaled_image_angles(world, image):
    assert classify_angles(world) is Gesture.UNKNOWN
    assert classify_angles(world, image) is Gesture.OPEN_HAND


@pytest.mark.parametrize(
    ('world', 'image', 'expected'),
    [
        ((170, 139, 170, 170), (175, 175, 175, 175), Gesture.UNKNOWN),
        ((170, 150, 170, 170), (175, 159, 175, 175), Gesture.UNKNOWN),
        ((170, 150, 170, 170), (175, None, 175, 175), Gesture.UNKNOWN),
        ((170, None, 170, 170), (175, 175, 175, 175), Gesture.UNKNOWN),
        ((170, 95, 175, 175), (175, 175, 175, 175), Gesture.UNKNOWN),
        ((95, 95, 95, 95), (175, 175, 175, 175), Gesture.CLOSED_FIST),
        ((170, 95, 95, 170), (175, 175, 175, 175), Gesture.ROCK_SIGN),
        (None, (175, 175, 175, 175), Gesture.NO_HAND),
        ((), (175, 175, 175, 175), Gesture.UNKNOWN),
    ],
)
def test_image_evidence_cannot_override_folds_invalid_world_or_missing_hand(world, image, expected):
    assert classify_angles(world, image) is expected


def test_image_angles_rescale_non_square_frames_and_use_width_for_depth():
    points = hand((160, 90, 150, 170))
    width, height = 640, 360
    normalized = [(x / width, y / height, z / width) for x, y, z in points]
    assert image_finger_angles(normalized, width, height) == pytest.approx(finger_angles(points))


def test_reverse_rock_pose_matches_live_diagnostic_angles():
    world = (163.7, 105.2, 116.3, 163.9)
    image = (173.3, 32.2, 25.7, 164.2)
    assert classify_angles(world) is Gesture.UNKNOWN
    assert classify_angles(world, image) is Gesture.ROCK_SIGN


@pytest.mark.parametrize(
    ('world', 'image'),
    [
        ((163.7, 105.2, 120.1, 163.9), (173.3, 32.2, 25.7, 164.2)),
        ((159.9, 105.2, 116.3, 163.9), (173.3, 32.2, 25.7, 164.2)),
        ((163.7, 105.2, 116.3, 163.9), (173.3, 32.2, 112.0, 164.2)),
        ((163.7, 105.2, None, 163.9), (173.3, 32.2, 25.7, 164.2)),
    ],
)
def test_reverse_rock_requires_agreement_without_weakening_the_primary_thresholds(world, image):
    assert classify_angles(world, image) is Gesture.UNKNOWN
