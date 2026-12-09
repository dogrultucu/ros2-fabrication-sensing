# Gesture-controlled fabrication demo

Status — verified on 2026-12-09. The camera detector, independent controller, and RViz visualizer were tested with synthetic gestures and demonstrated together live. [Test report](TEST_REPORT.md)

The MRAC 02 core exercise consists of a camera publisher and an independent ROS 2 subscriber. The subscriber interprets gestures as commands for a simulated fabrication cycle. An RViz package extends the demonstrated two-package system after a separate approval.

## Nodes and topics

| Package | Node | Subscribes | Publishes | Responsibility |
|---|---|---|---|---|
| `hand_detector` | `hand_detector_node` | — | `/hand_state`, `std_msgs/msg/Int32` | Read a camera index, video file, or Windows loopback MJPEG URL. Run MediaPipe Hand Landmarker, classify one hand, and optionally show landmarks and the exact label and number published for the frame. |
| `fabrication_controller` | `fabrication_controller_node` | `/hand_state` | `/fabrication_state`, `std_msgs/msg/Int32`, and `/fabrication_progress`, `std_msgs/msg/Float32` | Validate and stabilize gesture observations. Advance the state machine, own the simulation timers, and publish progress and state. |
| `fabrication_visualizer` | `fabrication_visualizer_node` | `/fabrication_state` and `/fabrication_progress` | `/fabrication_markers`, `visualization_msgs/msg/MarkerArray` | Turn controller state and progress into RViz geometry and a status label. |

`/hand_state` uses reliable, volatile QoS with depth 10 so a new controller waits for fresh gesture samples. State, progress, and marker arrays use reliable, transient-local QoS with depth 1. The visualizer and RViz display request retained messages so they can show the latest snapshot when started mid-cycle. The controller publishes `READY` at startup and publishes each subsequent state change.

The detector depends on `rclpy`, `std_msgs`, OpenCV, and MediaPipe. The controller depends on `rclpy` and `std_msgs` and can run without the detector installed. The visualizer uses `rclpy`, `std_msgs`, `geometry_msgs`, and `visualization_msgs`. Each node has a standalone entry point. The visualizer package ships `fabrication_demo.launch.py`. It starts the controller and visualizer and can also start the detector with the preview and RViz with the saved configuration.

The camera-free publisher is the separate `synthetic_hand_publisher` executable. It uses a startup-only `synthetic_state` parameter and publishes at 10 Hz. The camera detector defaults to the Windows loopback bridge and accepts startup overrides for `source`, `show_preview`, and `model_path`. The first two packages use `rcl_interfaces` for read-only startup parameters. `fabrication_controller` implements its clock-driven transitions in a pure Python module and exposes `gesture_stability_s`.

The Windows bridge binds to `127.0.0.1`, serves one client at a time, and limits encoded frames to 640 pixels wide while preserving aspect ratio. The WSL detector uses OpenCV's FFmpeg backend with bounded open and read calls for MJPEG. It passes strictly increasing millisecond timestamps to MediaPipe's video mode. A standalone virtual environment supplies vision dependencies and reuses the installed Jazzy Python libraries.

## Gesture observations

| Value | Label | Action when accepted |
|---|---|---|
| 0 | `NO_HAND` | None |
| 1 | `OPEN_HAND` | PRINT |
| 2 | `CLOSED_FIST` | SCAN |
| 3 | `ROCK_SIGN` | COMPLETE |
| 4 | `UNKNOWN` | None |

The demo is designed for one hand, shown back-of-hand toward the webcam. The pure classifier uses the angle at the middle joint (PIP) of the index, middle, ring, and little fingers. Its primary input is MediaPipe's estimated 3D world landmarks. A finger angle of at least 160° is extended and an angle of at most 110° is folded. The thumb is ignored in every class.

- Open hand — all four world angles at least 160°. The corroboration path also accepts an open hand when all four world angles are at least 140° and all four scaled image-landmark angles are at least 160°.
- Closed fist — all four fingers folded.
- Rock sign — index and little fingers extended, middle and ring fingers folded. A second path accepts the same pattern when the middle and ring world angles are at most 120° and the four scaled image angles confirm the full rock pattern. Index and little still require at least 160° in world space.
- Unknown — any other pattern or unusable world landmarks for a detected hand.

The corroboration paths use MediaPipe's normalized image landmarks scaled as `(x × width, y × height, z × width)`. The primary world-angle rules run first. The alternate paths require agreement from the four image angles and their corresponding world-angle bounds. The preview draws landmarks and displays both measurements without participating in the classification decision.

The model returning no detected hand maps to `NO_HAND`. A camera, stream, or model failure is logged and produces no hand-state sample. The OpenCV preview shows the landmarks and per-frame label from the publisher. Controller logs and RViz show the resulting fabrication state after command acceptance.

## Fabrication state and transitions

| Value | Fabrication state | Event that advances the cycle | Next state |
|---|---|---|---|
| 0 | `READY` | Fresh stable `OPEN_HAND` | `PRINTING` |
| 1 | `PRINTING` | Simulated print timer ends | `PRINTED` |
| 2 | `PRINTED` | Fresh stable `CLOSED_FIST` | `SCANNING` |
| 3 | `SCANNING` | Simulated scan timer ends | `SCANNED` |
| 4 | `SCANNED` | Fresh stable `ROCK_SIGN` | `COMPLETE` |
| 5 | `COMPLETE` | Terminal state for this demo | — |

The proposed default `gesture_stability_s` is 0.30 seconds. A command requires at least two consecutive matching samples spanning the threshold, measured against a monotonic clock. A different observation, an invalid value, or a gap greater than 0.50 seconds restarts the stability timer. `NO_HAND` and `UNKNOWN` issue no command. Invalid integer values produce a warning.

The matching gesture must first be observed in the state that accepts it, and each continuous presentation is consumed at most once. A `NO_HAND` observation or a different recognized gesture ends a presentation. Message loss, `UNKNOWN`, and invalid values interrupt timing while preserving the record of when the gesture first appeared. A gesture that begins too early must be released or changed and shown again. The controller logs rejected stable commands once per presentation. Proposed demo durations are five seconds for printing and four seconds for scanning, each timed by the controller after command acceptance. Relaunch the controller and visualizer together to run a fresh cycle.

## RViz extension

The controller publishes a monotonic fraction of the full simulated cycle on `/fabrication_progress`. It goes from 0 to 0.5 during printing, stays at 0.5 until scanning starts, and goes from 0.5 to 1 during scanning. It stays at 1 in `SCANNED` and `COMPLETE`. The visualizer uses the fabrication state to select the active geometry and clamps progress to that phase. State changes force fully completed stages to render in full, even if state and progress messages arrive in different orders.

While printing or scanning, the controller sends progress on its existing 20 Hz timer and sends exact boundary values with state changes. The visualizer renders a full retained snapshot when either input changes. It has no operation clock.

The `fabrication_demo` frame uses metres and is anchored by an identity static transform from the demo's `world` frame. A platform and nominal outline appear at `READY`. A `LINE_STRIP` marker reveals the 14-layer cylindrical toolpath and a cylinder marker follows the active nozzle position. During scanning, a `POINTS` marker reveals 864 deterministic samples around the component and a sphere shows the active scan position. A `TEXT_VIEW_FACING` marker shows the phase and its progress. The scene is labelled `SIMULATED PRINT / SYNTHETIC SCAN`. Both completed results remain at `WORK DONE`.

`MarkerArray` packages drawable objects and their presentation settings. A future inspection pipeline could use `PointCloud2` to transport timestamped XYZ samples and optional fields from a sensor. This demo's scan samples are generated geometry.

## Delivery order and verification

1. Establish the two Python packages and verify the ROS interfaces with a fake gesture publisher. Test the pure state machine with explicit timestamps for the legal cycle, early and out-of-order gestures, holds, gaps, no hand, unknown values, invalid integers, and the terminal state.
2. Test the standalone geometric classifier with synthetic landmarks for all five outputs, threshold edges, degenerate geometry, and rigidly rotated hands. Then test controlled video, followed by the live Windows camera through loopback MJPEG. Check the three gestures with the back of the hand visible. Capture one genuine screenshot per recognized command gesture in the live test.
3. After the core demo passes and the visualization extension is approved, test the RViz workflow with fake gestures. Check progressive rendering, a viewer started mid-cycle, and the complete state. Then record a short live webcam-to-RViz demo with the simulation label visible.
4. Maintain `PROMPTS.md` and test evidence as work proceeds. Prepare `SENSING.md` for the actual ceramic fabrication and assembly research, including when registered 3D surfaces are needed and how measurements would be validated. Public release follows review and explicit approval.

ROS 2 Jazzy on the existing WSL Ubuntu remains the execution target. The original course learning requirement uses the Humble tutorials, including the intermediate section. Package builds and any compatibility claims require execution on the relevant distribution.

## References

- [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python)
- [ROS 2 Jazzy RViz Marker display types](https://repo.test.ros2.org/en/jazzy/Tutorials/Intermediate/RViz/Marker-Display-types/Marker-Display-types.html)
- [ROS 2 Jazzy Quality of Service settings](https://repo.test.ros2.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html)
