"""Render the webcam and classification diagnostics with OpenCV."""

import cv2
from mediapipe.tasks.python import vision

from .gestures import FingerPose, Gesture, finger_pose


WINDOW = 'Hand gesture detection'
WIDTH = 900
HEADER = 76
FOOTER = 123
BACKGROUND = (30, 26, 23)
TEXT = (247, 241, 233)
MUTED = (192, 182, 170)
ACCENT = (173, 220, 111)
WARNING = (124, 188, 255)
FONT = cv2.FONT_HERSHEY_SIMPLEX
FINGER_NAMES = ('INDEX', 'MIDDLE', 'RING', 'LITTLE')
COMMANDS = {
    Gesture.OPEN_HAND: 'PRINT',
    Gesture.CLOSED_FIST: 'SCAN',
    Gesture.ROCK_SIGN: 'COMPLETE',
}


def put_text(canvas, text, position, size, color, thickness=1):
    cv2.putText(canvas, text, position, FONT, size, color, thickness, cv2.LINE_AA)


def render_preview(frame, landmarks, gesture, world_angles, image_angles, source_status, fps):
    height, width = frame.shape[:2]
    image_height = round(height * WIDTH / width)
    image = cv2.resize(frame, (WIDTH, image_height), interpolation=cv2.INTER_LINEAR)
    if len(landmarks) == 21:
        pixels = [(round(point.x * WIDTH), round(point.y * image_height)) for point in landmarks]
        for connection in vision.HandLandmarksConnections.HAND_CONNECTIONS:
            cv2.line(
                image, pixels[connection.start], pixels[connection.end], ACCENT, 2, cv2.LINE_AA,
            )
        for point in pixels:
            cv2.circle(image, point, 4, WARNING, -1, cv2.LINE_AA)

    canvas = cv2.copyMakeBorder(
        image, HEADER, FOOTER, 0, 0, cv2.BORDER_CONSTANT, value=BACKGROUND,
    )
    command = COMMANDS.get(gesture, 'NO COMMAND')
    label_color = ACCENT if gesture in COMMANDS else TEXT
    put_text(canvas, gesture.name, (22, 32), 0.87, label_color, 2)
    put_text(canvas, f'/hand_state {int(gesture)}  |  {command}', (23, 59), 0.59, TEXT)
    put_text(canvas, source_status, (682, 30), 0.53, ACCENT, 1)
    rate = '--' if fps is None else f'{fps:.1f}'
    put_text(canvas, f'{rate} processing FPS', (682, 57), 0.50, MUTED)

    footer_y = HEADER + image_height
    put_text(canvas, 'PIP JOINT ANGLES  /  WORLD AND IMAGE XYZ', (22, footer_y + 25), 0.52, MUTED)
    world = world_angles if world_angles is not None else (None,) * 4
    projected = image_angles if image_angles is not None else (None,) * 4
    for index, (name, angle, image_angle) in enumerate(zip(FINGER_NAMES, world, projected)):
        x = 22 + index * 222
        pose = finger_pose(angle)
        color = {
            FingerPose.EXTENDED: ACCENT,
            FingerPose.BORDERLINE: WARNING,
        }.get(pose, TEXT)
        world_label = '--' if angle is None else f'{angle:.1f} deg  {pose.value}'
        image_label = '--' if image_angle is None else f'{image_angle:.1f} deg'
        put_text(canvas, name, (x, footer_y + 53), 0.57, TEXT, 2)
        put_text(canvas, world_label, (x, footer_y + 79), 0.49, color)
        put_text(canvas, f'Image {image_label}', (x, footer_y + 103), 0.49, MUTED)
    return canvas
