# ROS 2 learning notes

The course references Humble. Phase 01 used the existing Jazzy installation for hands-on work and reviewed the Humble intermediate launch and testing documentation. Completion of the full Humble tutorial sequence is pending.

## Concepts exercised on Jazzy

| Concept | How it appears here | Command | What to explain |
|---|---|---|---|
| Node | Detector and controller run independently. | `ros2 node list` | A node is a participant in the ROS graph. A package can install more than one node executable. |
| Topic and message | Two named streams use `std_msgs/msg/Int32`. The two streams assign different meanings to the same numeric representation. | `ros2 topic list`, `ros2 interface show std_msgs/msg/Int32` | ROS checks the message type. The application defines the meaning of each number. |
| Publisher and subscriber | The detector publishes hand observations. The controller subscribes and publishes its own state. The ROS CLI can also publish hand observations. | `ros2 topic info /hand_state --verbose`, `ros2 topic echo /hand_state` | A subscriber depends on a topic, message type, and compatible QoS. It can receive valid observations from any compatible publisher. |
| Parameters | `synthetic_state` selects the test observation. `gesture_stability_s` controls how long a gesture must persist. | `ros2 param get /fabrication_controller_node gesture_stability_s` | Both parameters are supplied at startup and read-only while the node runs. |
| QoS and discovery | Hand observations are volatile. The last fabrication state is retained by its active publisher for transient-local subscribers. | `ros2 topic info /hand_state --verbose`, `ros2 topic echo /fabrication_state --qos-durability transient_local` | Discovery finds compatible endpoints. A newly started state observer can receive the latest retained value. |
| Workspace, ament, colcon | `src/` contains two `ament_python` packages. Sourcing `install/setup.bash` adds the built packages to the current shell. | `colcon list --base-paths src`, `colcon build --symlink-install`, `ros2 pkg executables hand_detector` | `package.xml` declares ROS metadata. The ament resource marker makes the package discoverable, and setuptools installs the console entry point. |
| Testing | Pure state-machine tests use explicit timestamps. The publisher test checks the actual ROS message received. | `colcon test --return-code-on-test-failure`, `colcon test-result --verbose` | Deterministic unit tests can cover time boundaries without waiting five seconds. A separate ROS check establishes that messages reach subscribers. |

## Manual terminal exercise

The project author ran the controller, CLI gesture publisher, and state observer in three panes. The publisher sent `3` on `/hand_state` for `ROCK_SIGN`. The controller accepted it in `SCANNED` and the observer read `5` on `/fabrication_state` for `COMPLETE`. The topic determines what each `Int32` value means. [Manual test evidence](TEST_REPORT.md#phase-01-manual-integration-test)

## Phase 02 gesture observations

MediaPipe locates 21 landmarks for one detected hand. Each landmark is an estimated position. We draw the image coordinates in OpenCV and use the 3D world coordinates for the angles. The three landmarks for each calculation are the base joint (MCP), the middle joint (PIP), and the joint closer to the fingertip (DIP).

```text
Extended                       Folded
MCP ───── PIP ───── DIP         MCP ───── PIP
          angle ≈ 180°                    │ angle ≈ 90°
                                          DIP
```

The vectors from PIP to MCP and from PIP to DIP define the angle. Their normalized dot product gives the cosine of that angle. Rotation preserves the angle for exact 3D coordinates. In a webcam image MediaPipe estimates the coordinates from one view, so the estimates can change as the hand turns.

The primary rule scores every world angle at or above 160° as extended and every angle at or below 110° as folded. Angles in between are borderline. A frontal open hand in the screenshot replay had a borderline middle-finger world angle of 153.8° even though the same finger's scaled image-landmark angle was 171.4°. Image landmarks corroborate `OPEN_HAND` when all four image angles pass 160° and every world angle is at least 140°.

The reverse rock screenshot showed a world ring-finger angle of 116.3° and an image-derived angle of 25.7°. The rock-sign corroboration path allows at most 120° on the two folded world fingers while requiring both extended world fingers to pass 160° and all four image fingers to match the rock pattern. The preview can show a borderline world finger alongside an accepted gesture because the second coordinate representation supplies corroborating evidence. Fist classification uses the primary world-angle pattern.

MediaPipe normalizes image width and height independently. We scale normalized `x` and `y` by their corresponding image dimensions before computing an angle, and use the width scale for the relative `z`. Image-landmark depth remains an estimate from the camera view. [MediaPipe output coordinate spaces](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python#task-output)

The thumb is ignored. A thumbs-up can therefore look like a closed fist to this rule. Use one extended index finger and fold the other three fingers when testing `UNKNOWN`.

### Camera transport and commands

Windows OpenCV owns the webcam. The bridge JPEG-encodes each frame and returns the frames as successive parts of one HTTP response. That format is MJPEG. The listener binds to `127.0.0.1`, which WSL2 mirrored networking can reach. WSL OpenCV decodes the stream before the ROS detector runs inference. ROS carries the resulting integer observation.

| Command component | Role in the experiment |
|---|---|
| `python .\scripts\webcam_mjpeg_server.py` | Starts the webcam bridge in Windows PowerShell. |
| `--camera 0 --port 8090` | Selects the first Windows webcam and the local HTTP port. |
| `ros2 run hand_detector hand_detector_node` | Finds the package's installed detector executable in Ubuntu and starts it. |
| `--ros-args -p show_preview:=true` | Tells ROS to enable the OpenCV preview at node startup. |
| `ros2 topic echo /hand_state std_msgs/msg/Int32` | Prints the incoming gesture observations in the observer pane. |
| `--qos-reliability reliable` | Requests reliable message delivery for that observer. |

During the live exercise, compare the numeric value in the preview with the observer value. Then compare both with the controller log. A frame's gesture classification appears during the controller's 0.30-second stability period, before the command can be accepted. [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) · [Microsoft WSL mirrored networking](https://learn.microsoft.com/en-us/windows/wsl/networking)

## Phase 03 RViz and launch

`/fabrication_state` selects which geometry should appear. `/fabrication_progress` supplies the amount to reveal. For example, 0.75 means scanning is halfway through because the interval from 0.5 to 1 belongs to scanning. The controller uses one monotonic clock for the transition and progress. RViz displays the resulting scene in the `fabrication_demo` frame.

`MarkerArray` is a batch of instructions for drawing the platform, line path, points and text. A `POINTS` marker needs only coordinates, size and color. `PointCloud2` is a data message that describes coordinates and optional fields, such as a measurement intensity. This scene's synthetic samples are drawn through `MarkerArray`. [RViz marker types](https://repo.test.ros2.org/en/jazzy/Tutorials/Intermediate/RViz/Marker-Display-types/Marker-Display-types.html)

| Command component | Role in the experiment |
|---|---|
| `ros2 launch fabrication_visualizer fabrication_demo.launch.py` | Starts the installed launch description, which supervises the individual nodes and loads the saved RViz config. |
| `use_camera:=false` | Skips the camera detector so the CLI can supply fake gestures. |
| `ros2 topic echo /fabrication_progress std_msgs/msg/Float32 --qos-durability transient_local` | Shows the cycle fraction. The QoS option requests the latest retained sample when joining late. |
| `rviz2 -d <config>` | Opens RViz with the selected display, fixed frame and view. |

`ros2 run` starts one installed executable directly. `ros2 launch` starts several processes, supplies their parameters and allows them to be stopped together. [ROS 2 launch tutorial](https://repo.test.ros2.org/en/jazzy/Tutorials/Intermediate/Launch/Creating-Launch-Files.html)

## Intermediate material reviewed

- **Launch files.** Reviewed the Humble tutorial on starting multiple nodes and passing parameters. We currently run the two nodes separately. A later launch file will start them together. [Humble launch tutorial](https://repo.test.ros2.org/en/humble/Tutorials/Intermediate/Launch/Creating-Launch-Files.html)
- **Testing.** Reviewed the Humble testing introduction and applied the idea of separating framework-independent behavior from the ROS adapter. [Humble testing introduction](https://repo.test.ros2.org/en/humble/Tutorials/Intermediate/Testing/Testing-Main.html)
- A static `tf2` transform was applied in the RViz demo and checked in the configured view. The complete Humble intermediate sequence, including its services/actions exercises and `tf2` tutorials, was not completed in this project. [Humble tutorial index](https://repo.test.ros2.org/en/humble/Tutorials.html)

The Jazzy publisher/subscriber example and QoS reference informed the package and message setup. [Jazzy Python publisher and subscriber tutorial](https://repo.test.ros2.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) · [Jazzy QoS reference](https://repo.test.ros2.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html)
