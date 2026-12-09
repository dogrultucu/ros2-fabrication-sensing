"""Start the simulated fabrication demo and its optional camera and RViz viewers."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    namespace = LaunchConfiguration('namespace')
    source = LaunchConfiguration('source')
    show_preview = LaunchConfiguration('show_preview')
    config = PathJoinSubstitution([
        FindPackageShare('fabrication_visualizer'), 'config', 'fabrication.rviz',
    ])
    return LaunchDescription([
        DeclareLaunchArgument('namespace', default_value='', description='ROS namespace for the demo.'),
        DeclareLaunchArgument('use_camera', default_value='true', description='Start hand detection.'),
        DeclareLaunchArgument('use_rviz', default_value='true', description='Open the saved RViz view.'),
        DeclareLaunchArgument('show_preview', default_value='true', description='Show the camera panel.'),
        DeclareLaunchArgument(
            'source', default_value='http://127.0.0.1:8090/stream.mjpg',
            description='Camera index, local file, or MJPEG URL.',
        ),
        Node(
            package='hand_detector', executable='hand_detector_node', namespace=namespace,
            condition=IfCondition(LaunchConfiguration('use_camera')), output='screen',
            parameters=[{
                'source': ParameterValue(source, value_type=str),
                'show_preview': ParameterValue(show_preview, value_type=bool),
            }],
        ),
        Node(
            package='fabrication_controller', executable='fabrication_controller_node',
            namespace=namespace, output='screen',
        ),
        Node(
            package='fabrication_visualizer', executable='fabrication_visualizer_node',
            namespace=namespace, output='screen',
            remappings=[('/tf_static', 'tf_static')],
        ),
        Node(
            package='rviz2', executable='rviz2', namespace=namespace,
            arguments=['-d', config], output='screen',
            remappings=[
                ('/fabrication_markers', 'fabrication_markers'), ('/tf_static', 'tf_static'),
            ],
            condition=IfCondition(LaunchConfiguration('use_rviz')),
        ),
    ])
