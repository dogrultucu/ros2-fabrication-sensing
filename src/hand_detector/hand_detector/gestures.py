"""Classify one hand from MediaPipe's 21 three-dimensional landmarks."""

from enum import Enum, IntEnum
from math import acos, degrees, hypot, isfinite


class Gesture(IntEnum):
    NO_HAND = 0
    OPEN_HAND = 1
    CLOSED_FIST = 2
    ROCK_SIGN = 3
    UNKNOWN = 4


class FingerPose(Enum):
    EXTENDED = 'EXTENDED'
    FOLDED = 'FOLDED'
    BORDERLINE = 'BORDERLINE'
    INVALID = 'INVALID'


# MCP, PIP, and DIP of each finger, in index-to-little order.
FINGER_JOINTS = ((5, 6, 7), (9, 10, 11), (13, 14, 15), (17, 18, 19))
EXTENDED_DEGREES = 160.0
FOLDED_DEGREES = 110.0
OPEN_WORLD_MIN_DEGREES = 140.0
ROCK_WORLD_MAX_FOLDED_DEGREES = 120.0
ROCK_PATTERN = (FingerPose.EXTENDED, FingerPose.FOLDED, FingerPose.FOLDED, FingerPose.EXTENDED)


def joint_angle(base, joint, tip) -> float | None:
    """Measure the angle at the joint, or return None for invalid segments."""
    if not len(base) == len(joint) == len(tip) == 3:
        return None

    incoming = tuple(a - b for a, b in zip(base, joint))
    outgoing = tuple(a - b for a, b in zip(tip, joint))
    first_length = hypot(*incoming)
    second_length = hypot(*outgoing)
    if not (
        first_length > 0
        and second_length > 0
        and isfinite(first_length)
        and isfinite(second_length)
    ):
        return None

    cosine = sum(
        (a / first_length) * (b / second_length)
        for a, b in zip(incoming, outgoing)
    )
    return degrees(acos(max(-1.0, min(1.0, cosine))))


def finger_angles(landmarks):
    """Return PIP angles in index, middle, ring, and little finger order."""
    if landmarks is None:
        return None
    if len(landmarks) != 21:
        return (None,) * len(FINGER_JOINTS)

    return tuple(
        joint_angle(landmarks[mcp], landmarks[pip], landmarks[dip])
        for mcp, pip, dip in FINGER_JOINTS
    )


def image_finger_angles(landmarks, width: int, height: int):
    """Scale normalized image landmarks to a common pixel-relative basis."""
    if landmarks is None:
        return None
    return finger_angles([(x * width, y * height, z * width) for x, y, z in landmarks])


def finger_pose(angle: float | None) -> FingerPose:
    if angle is None:
        return FingerPose.INVALID
    if angle >= EXTENDED_DEGREES:
        return FingerPose.EXTENDED
    if angle <= FOLDED_DEGREES:
        return FingerPose.FOLDED
    return FingerPose.BORDERLINE


def classify_angles(world_angles, image_angles=None) -> Gesture:
    """Classify four fingers, using image angles to corroborate borderline poses."""
    if world_angles is None:
        return Gesture.NO_HAND
    if len(world_angles) != len(FINGER_JOINTS):
        return Gesture.UNKNOWN

    poses = tuple(finger_pose(angle) for angle in world_angles)
    if poses == (FingerPose.EXTENDED,) * 4:
        return Gesture.OPEN_HAND
    if poses == (FingerPose.FOLDED,) * 4:
        return Gesture.CLOSED_FIST
    if poses == ROCK_PATTERN:
        return Gesture.ROCK_SIGN
    if image_angles is None:
        return Gesture.UNKNOWN

    image_poses = tuple(finger_pose(angle) for angle in image_angles)
    if image_poses == (FingerPose.EXTENDED,) * 4 and all(
        angle is not None and angle >= OPEN_WORLD_MIN_DEGREES for angle in world_angles
    ):
        return Gesture.OPEN_HAND

    if (
        image_poses == ROCK_PATTERN
        and poses[0] is FingerPose.EXTENDED
        and poses[3] is FingerPose.EXTENDED
        and all(
            angle is not None and angle <= ROCK_WORLD_MAX_FOLDED_DEGREES
            for angle in world_angles[1:3]
        )
    ):
        return Gesture.ROCK_SIGN
    return Gesture.UNKNOWN


def classify(landmarks) -> Gesture:
    """Classify a single hand using only its 3D world landmarks."""
    return classify_angles(finger_angles(landmarks))
