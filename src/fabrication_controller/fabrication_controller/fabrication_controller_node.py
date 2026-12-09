"""ROS adapter for the simulated fabrication cycle."""

from contextlib import suppress
from time import monotonic_ns

import rclpy
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import Float32, Int32

from .cycle import Decision, FabricationCycle, Gesture, State


class FabricationController(Node):
    """Translate hand messages into retained fabrication state updates."""

    def __init__(self):
        super().__init__('fabrication_controller_node')
        stability_s = self.declare_parameter(
            'gesture_stability_s', 0.30,
            ParameterDescriptor(
                description='Seconds of matching hand observations required at startup.',
                read_only=True,
            ),
        ).value
        self.cycle = FabricationCycle(stability_s)

        state_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.publisher = self.create_publisher(Int32, 'fabrication_state', state_qos)
        self.progress_publisher = self.create_publisher(Float32, 'fabrication_progress', state_qos)
        self.subscription = self.create_subscription(Int32, 'hand_state', self.on_hand, 10)
        self.timer = self.create_timer(
            0.05, self.on_tick, clock=Clock(clock_type=ClockType.STEADY_TIME),
        )
        self.publish_state(monotonic_ns())

    def on_hand(self, message):
        now = monotonic_ns()
        decision = self.cycle.observe(message.data, now)
        if decision is Decision.INVALID:
            self.get_logger().warning(
                f'Invalid hand state {message.data}', throttle_duration_sec=1.0,
            )
        elif decision is Decision.REJECTED:
            gesture = Gesture(message.data).name
            self.get_logger().warning(f'Rejected {gesture} in {self.cycle.state.name}')
        elif decision is Decision.ACCEPTED:
            self.get_logger().info(f'Accepted {Gesture(message.data).name}')
            self.publish_state(now)

    def on_tick(self):
        now = monotonic_ns()
        if self.cycle.advance(now):
            self.publish_state(now)
        elif self.cycle.state in (State.PRINTING, State.SCANNING):
            self.publish_progress(now)

    def publish_progress(self, now):
        self.progress_publisher.publish(Float32(data=self.cycle.progress(now)))

    def publish_state(self, now):
        self.publisher.publish(Int32(data=int(self.cycle.state)))
        self.publish_progress(now)
        self.get_logger().info(f'Fabrication state {self.cycle.state.name} (simulation)')


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = FabricationController()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        with suppress(KeyboardInterrupt):
            if node is not None:
                node.destroy_node()
        rclpy.try_shutdown()
