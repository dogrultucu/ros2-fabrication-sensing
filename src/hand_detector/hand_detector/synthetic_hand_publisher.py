"""Publish a fixed hand observation for camera-free ROS tests."""

import rclpy
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Int32


class SyntheticHandPublisher(Node):
    """Exercise the hand-state interface with a fixed, explicit input."""

    def __init__(self):
        super().__init__('synthetic_hand_publisher')
        self.state = self.declare_parameter(
            'synthetic_state', 0,
            ParameterDescriptor(
                description='Synthetic hand observation from 0 to 4.',
                read_only=True,
            ),
        ).value
        if self.state not in range(5):
            raise ValueError('synthetic_state must be an integer from 0 to 4')

        self.publisher = self.create_publisher(Int32, 'hand_state', 10)
        self.timer = self.create_timer(0.1, self.publish_state)
        self.get_logger().info(f'Publishing synthetic hand state {self.state} at 10 Hz')

    def publish_state(self):
        self.publisher.publish(Int32(data=self.state))


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = SyntheticHandPublisher()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
