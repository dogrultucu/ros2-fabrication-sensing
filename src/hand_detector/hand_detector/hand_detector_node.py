"""Publish geometric hand gestures from a camera, video, or MJPEG stream."""

from contextlib import ExitStack, suppress
from math import isfinite
from pathlib import Path
import sys
from time import monotonic, monotonic_ns, sleep

import cv2
import mediapipe as mp
from mediapipe.tasks.python import vision
import rclpy
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Int32

from .gestures import classify_angles, finger_angles, image_finger_angles
from .preview import WINDOW, WIDTH, render_preview


DEFAULT_SOURCE = 'http://127.0.0.1:8090/stream.mjpg'


def run_detector(node: Node):
    """Read frames and keep inference, preview, and publication in order."""
    startup_only = ParameterDescriptor(read_only=True)
    source = node.declare_parameter('source', DEFAULT_SOURCE, startup_only).value
    preview = node.declare_parameter('show_preview', False, startup_only).value
    default_model = Path(sys.prefix) / 'models' / 'hand_landmarker.task'
    model = Path(node.declare_parameter('model_path', str(default_model), startup_only).value)
    model = model.expanduser()
    if not model.is_file():
        raise FileNotFoundError(f'Hand Landmarker model not found at {model}')

    is_stream = source.startswith(('http://', 'https://'))
    is_camera = source.isdecimal()
    is_video_file = not (is_stream or is_camera)
    if is_video_file and not Path(source).expanduser().is_file():
        raise FileNotFoundError(f'Video file not found: {source}')

    with ExitStack() as resources:
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
        )
        landmarker = resources.enter_context(vision.HandLandmarker.create_from_options(options))
        if is_stream:
            capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG, [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 4000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC, 2500,
            ])
        elif is_camera:
            capture = cv2.VideoCapture(int(source))
        else:
            capture = cv2.VideoCapture(str(Path(source).expanduser()))
        resources.callback(capture.release)
        if not capture.isOpened():
            raise RuntimeError(f'Could not open video source {source!r}')
        source_status = 'VIDEO PLAYING'
        if is_stream:
            source_status = 'MJPEG CONNECTED'
        elif is_camera:
            source_status = 'CAMERA CONNECTED'
        if preview:
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_GUI_NORMAL)
            cv2.resizeWindow(WINDOW, WIDTH, 705)
            resources.callback(cv2.destroyAllWindows)

        publisher = node.create_publisher(Int32, 'hand_state', 10)
        fps = capture.get(cv2.CAP_PROP_FPS) if is_video_file else 0
        period = 1.0 / fps if isfinite(fps) and fps > 0 else 0
        node.get_logger().info(f'Video source {source!r} opened')
        previous = None
        timestamp_ms = -1
        frames = 0
        rate_started = monotonic()
        rate_frames = 0
        processing_fps = None
        while rclpy.ok():
            started = monotonic()
            ok, frame = capture.read()
            if not rclpy.ok():
                break
            if not ok or frame is None:
                if is_video_file and frames > 0:
                    node.get_logger().info(f'Video ended after {frames} frames')
                    break
                raise RuntimeError(f'Could not read a frame from {source!r}')

            timestamp_ms = max(timestamp_ms + 1, monotonic_ns() // 1_000_000)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = landmarker.detect_for_video(image, timestamp_ms)
            landmarks = result.hand_landmarks[0] if result.hand_landmarks else []
            world = result.hand_world_landmarks[0] if result.hand_world_landmarks else []
            height, width = frame.shape[:2]
            world_angles = finger_angles([(p.x, p.y, p.z) for p in world] if landmarks else None)
            image_angles = image_finger_angles(
                [(p.x, p.y, p.z) for p in landmarks] if landmarks else None, width, height,
            )
            gesture = classify_angles(world_angles, image_angles)

            publisher.publish(Int32(data=int(gesture)))
            if gesture != previous:
                node.get_logger().info(f'Hand state {int(gesture)} {gesture.name}')
                previous = gesture
            frames += 1

            if preview:
                rate_frames += 1
                now = monotonic()
                if now - rate_started >= 0.5:
                    processing_fps = rate_frames / (now - rate_started)
                    rate_started, rate_frames = now, 0
                canvas = render_preview(
                    frame, landmarks, gesture, world_angles, image_angles,
                    source_status, processing_fps,
                )
                cv2.imshow(WINDOW, canvas)
                if (cv2.waitKey(1) & 0xFF) in (ord('q'), 27):
                    break
                if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break

            rclpy.spin_once(node, timeout_sec=0)
            if period:
                sleep(max(0.0, period - (monotonic() - started)))


def main(args=None):
    rclpy.init(args=args)
    node = Node('hand_detector_node')
    try:
        run_detector(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except (OSError, RuntimeError, ValueError, cv2.error) as error:
        print(f'hand_detector: {error}', file=sys.stderr)
        return 1
    finally:
        with suppress(KeyboardInterrupt):
            node.destroy_node()
        rclpy.try_shutdown()
