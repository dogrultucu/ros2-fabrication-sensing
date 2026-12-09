"""Translate authoritative fabrication status into standard RViz markers."""

from contextlib import suppress
from math import isfinite

from geometry_msgs.msg import Point, TransformStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import Float32, Int32
from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster
from visualization_msgs.msg import Marker, MarkerArray

from .scene import FRAME_ID, OUTLINE, State, scene_for


STAGE_HINT = {
    State.READY: 'Show an open hand to print',
    State.PRINTING: 'Layer deposition',
    State.PRINTED: 'Show a fist to scan',
    State.SCANNING: 'Sampling the synthetic surface',
    State.SCANNED: 'Show the rock sign to finish',
    State.COMPLETE: 'Print and scan complete',
}


def marker(stamp, marker_id, kind, color, scale, *,
           position=(0.0, 0.0, 0.0), points=(), text='', visible=True):
    result = Marker()
    result.header.frame_id = FRAME_ID
    result.header.stamp = stamp
    result.ns = FRAME_ID
    result.id = marker_id
    result.type = kind
    result.action = Marker.ADD if visible else Marker.DELETE
    result.pose.position = Point(x=position[0], y=position[1], z=position[2])
    result.pose.orientation.w = 1.0
    result.scale.x, result.scale.y, result.scale.z = scale
    result.color.r, result.color.g, result.color.b, result.color.a = color
    result.points = [Point(x=x, y=y, z=z) for x, y, z in points]
    result.text = text
    return result


def scene_markers(state: State, progress: float, stamp) -> MarkerArray:
    scene = scene_for(state, progress)
    nozzle = scene.nozzle or (0.0, 0.0, 0.0)
    scanner = scene.scanner or (0.0, 0.0, 0.0)
    title = 'WORK DONE' if state is State.COMPLETE else state.name
    detail = STAGE_HINT[state]
    if state is State.PRINTING:
        detail += f'   {scene.print_fraction:.0%}'
    elif state is State.SCANNING:
        detail += f'   {scene.scan_fraction:.0%}'

    return MarkerArray(markers=[
        marker(stamp, 0, Marker.CUBE, (0.23, 0.28, 0.33, 1.0), (0.34, 0.30, 0.018),
               position=(0.0, 0.0, -0.009)),
        marker(stamp, 1, Marker.LINE_LIST, (0.59, 0.67, 0.71, 0.55), (0.002, 0.0, 0.0),
               points=OUTLINE, visible=state < State.PRINTED),
        marker(stamp, 2, Marker.LINE_STRIP, (0.90, 0.48, 0.32, 1.0), (0.010, 0.0, 0.0),
               points=scene.printed, visible=len(scene.printed) >= 2),
        marker(stamp, 3, Marker.CYLINDER, (0.86, 0.89, 0.92, 1.0), (0.015, 0.015, 0.036),
               position=(nozzle[0], nozzle[1], nozzle[2] + 0.021),
               visible=scene.nozzle is not None),
        marker(stamp, 4, Marker.POINTS, (0.39, 0.85, 0.95, 1.0), (0.004, 0.004, 0.0),
               points=scene.scanned, visible=bool(scene.scanned)),
        marker(stamp, 5, Marker.SPHERE, (0.83, 1.0, 0.59, 1.0), (0.015, 0.015, 0.015),
               position=scanner, visible=scene.scanner is not None),
        marker(stamp, 6, Marker.TEXT_VIEW_FACING, (0.97, 0.96, 0.92, 1.0), (0.012, 0.0, 0.029),
               position=(0.0, 0.0, 0.28), text=title),
        marker(stamp, 7, Marker.TEXT_VIEW_FACING, (0.73, 0.81, 0.85, 1.0), (0.006, 0.0, 0.014),
               position=(0.0, 0.0, 0.245), text=detail),
        marker(stamp, 8, Marker.TEXT_VIEW_FACING, (0.62, 0.81, 0.88, 1.0), (0.006, 0.0, 0.015),
               position=(0.0, 0.0, 0.323), text='SIMULATED PRINT / SYNTHETIC SCAN'),
    ])


class FabricationVisualizer(Node):
    def __init__(self):
        super().__init__('fabrication_visualizer_node')
        self.state = None
        self.progress = 0.0
        retained = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.frame_broadcaster = StaticTransformBroadcaster(self)
        frame = TransformStamped()
        frame.header.stamp = self.get_clock().now().to_msg()
        frame.header.frame_id = 'world'
        frame.child_frame_id = FRAME_ID
        frame.transform.rotation.w = 1.0
        self.frame_broadcaster.sendTransform(frame)
        self.publisher = self.create_publisher(MarkerArray, 'fabrication_markers', retained)
        self.create_subscription(Int32, 'fabrication_state', self.on_state, retained)
        self.create_subscription(Float32, 'fabrication_progress', self.on_progress, retained)

    def on_state(self, message):
        try:
            self.state = State(message.data)
        except ValueError:
            self.get_logger().warning(f'Invalid fabrication state {message.data}')
            return
        self.publish_scene()

    def on_progress(self, message):
        if not isfinite(message.data) or not 0.0 <= message.data <= 1.0:
            self.get_logger().warning(f'Invalid fabrication progress {message.data}')
            return
        self.progress = message.data
        self.publish_scene()

    def publish_scene(self):
        if self.state is not None:
            stamp = self.get_clock().now().to_msg()
            self.publisher.publish(scene_markers(self.state, self.progress, stamp))


def main(args=None):
    rclpy.init(args=args)
    node = FabricationVisualizer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        with suppress(KeyboardInterrupt):
            node.destroy_node()
        rclpy.try_shutdown()
