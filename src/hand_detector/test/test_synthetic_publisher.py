from time import monotonic

import pytest
import rclpy
from std_msgs.msg import Int32

from hand_detector.synthetic_hand_publisher import SyntheticHandPublisher


def test_publisher_sends_the_configured_state():
    rclpy.init(args=['--ros-args', '-p', 'synthetic_state:=3'])
    node = None
    try:
        node = SyntheticHandPublisher()
        observed = []
        node.create_subscription(Int32, 'hand_state', observed.append, 10)

        deadline = monotonic() + 3
        while not observed and monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)

        assert observed
        assert observed[0].data == 3
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


def test_publisher_rejects_an_out_of_range_state():
    rclpy.init(args=['--ros-args', '-p', 'synthetic_state:=5'])
    try:
        with pytest.raises(ValueError, match='synthetic_state must be'):
            SyntheticHandPublisher()
    finally:
        rclpy.try_shutdown()
