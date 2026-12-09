# Gesture-Controlled Print & Scan Pipeline

IAAC Barcelona · MRAC 02 · Advanced Technology

A ROS 2 coursework project that turns webcam hand gestures into commands for a simulated fabrication cycle. An open hand requests printing, a closed fist requests scanning, and a rock sign ends the cycle.

The detector accepts video or a live camera stream and publishes per-frame observations. The controller runs the simulated state machine independently of the detector. A separate synthetic publisher remains available for camera-free experiments.

The live webcam recording shows the corrected open-hand recognition and all five gesture values on the preview and ROS observer. [Face-blurred Phase 02 video](docs/media/phase-02-live-gesture-demo.mp4) · [Test evidence](docs/TEST_REPORT.md#phase-02-open-hand-regression)

## Live demonstration

| Ready · no hand | Printing · open hand |
|---|---|
| ![NO_HAND and READY](docs/media/phase-03-ready.png) | ![OPEN_HAND and printing at 72 percent](docs/media/phase-03-printing.png) |
| **Scanning · closed fist** | **Work done · rock sign** |
| ![CLOSED_FIST and scanning at 52 percent](docs/media/phase-03-scanning.png) | ![ROCK_SIGN and WORK DONE](docs/media/phase-03-complete.png) |

These are author-captured screenshots of the live setup. Faces and visible local window identifiers were obscured for publication.

The project author also ran the cycle manually in three Ubuntu WSL2 terminal panes. ROS CLI gesture messages drove the observer through `0 → 1 → 2 → 3 → 4 → 5`. [Manual test and screenshot](docs/TEST_REPORT.md#phase-01-manual-integration-test)

```mermaid
flowchart LR
    camera["Windows webcam"] --> bridge["OpenCV MJPEG bridge"]
    bridge -->|"HTTP loopback · JPEG frames"| detector["WSL hand_detector_node<br/>MediaPipe and geometric classification"]
    cli["Synthetic publisher or ROS CLI<br/>Camera-free test input"]
    controller["fabrication_controller_node<br/>Stability checks and timed simulation"]
    state["Observed fabrication state"]
    detector -->|"/hand_state · Int32"| controller
    cli -->|"/hand_state · Int32"| controller
    controller -->|"/fabrication_state · Int32"| state
    controller -->|"state and /fabrication_progress · Float32"| visualizer["Fabrication visualizer"]
    visualizer -->|"/fabrication_markers · MarkerArray"| rviz["RViz"]
```

## Message contract

| Topic | Message | Values |
|---|---|---|
| `/hand_state` | `std_msgs/msg/Int32` | `0 NO_HAND`, `1 OPEN_HAND`, `2 CLOSED_FIST`, `3 ROCK_SIGN`, `4 UNKNOWN` |
| `/fabrication_state` | `std_msgs/msg/Int32` | `0 READY`, `1 PRINTING`, `2 PRINTED`, `3 SCANNING`, `4 SCANNED`, `5 COMPLETE` |
| `/fabrication_progress` | `std_msgs/msg/Float32` | Single-cycle fraction. Printing fills `0–0.5`, scanning fills `0.5–1`. |
| `/fabrication_markers` | `visualization_msgs/msg/MarkerArray` | Platform, nominal outline, deposited path, nozzle, synthetic scan points, scan indicator, and status in the `fabrication_demo` frame. |

The controller accepts a new stable presentation for each command. The default `gesture_stability_s` is 0.30 seconds and can be overridden at startup. Printing and scanning are timed simulations of five and four seconds. The controller publishes each state change and retains the current state for late subscribers.

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> PRINTING: OPEN_HAND
    PRINTING --> PRINTED: 5 s
    PRINTED --> SCANNING: CLOSED_FIST
    SCANNING --> SCANNED: 4 s
    SCANNED --> COMPLETE: ROCK_SIGN
```

The detector measures the PIP angle of the index, middle, ring and little fingers. `OPEN_HAND` requires all four world angles at least 160°, or all four world angles at least 140° with all four scaled image-landmark angles at least 160°. The second path handles borderline estimated angles. Pose and occlusion still affect recognition. [Gesture geometry](docs/LEARNING_NOTES.md#phase-02-gesture-observations)

## Build and test in Ubuntu

Use ROS 2 Jazzy on WSL Ubuntu 24.04 with Python 3.12, colcon, pytest, and Python's venv module. Run these commands from the repository root in Ubuntu. A separate vision build selects the virtual environment's Python while keeping the system ROS libraries available.

```bash
source /opt/ros/jazzy/setup.bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-vision.txt
mkdir -p .venv/models
curl -fL https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task \
  -o .venv/models/hand_landmarker.task
.venv/bin/python /usr/bin/colcon --log-base log/vision build --symlink-install \
  --build-base build/vision --install-base install/vision
source install/vision/setup.bash
.venv/bin/python /usr/bin/colcon --log-base log/vision test \
  --build-base build/vision --install-base install/vision --return-code-on-test-failure
.venv/bin/python /usr/bin/colcon test-result --test-result-base build/vision --verbose
```

The model is Google's Hand Landmarker float16 release 1. The downloaded file used in this project has SHA-256 `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`. The bridge uses Windows Python 3 with OpenCV. The tested host used Python 3.10.11 and OpenCV 4.13.0.

## Run the webcam demo

From the repository root in **Windows PowerShell**, start the bridge and leave it running.

```powershell
python .\scripts\webcam_mjpeg_server.py --camera 0 --port 8090
```

In each **Ubuntu WSL** pane, start from the repository root and load the same ROS environment.

```bash
source /opt/ros/jazzy/setup.bash
source install/vision/setup.bash
export ROS_DOMAIN_ID=0
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
```

Stop any previous Phase 01 nodes with Ctrl+C in their terminals. In **pane 1**, start the local ROS CLI daemon and the controller. Start the observer in **pane 3**, then the detector in **pane 2**. Keep all three running during the test.

```bash
# Pane 1
ros2 daemon start
ros2 run fabrication_controller fabrication_controller_node

# Pane 3
ros2 topic echo /hand_state std_msgs/msg/Int32 --qos-reliability reliable

# Pane 2
ros2 run hand_detector hand_detector_node --ros-args -p show_preview:=true
```

The detector defaults to `http://127.0.0.1:8090/stream.mjpg`. Its preview shows the landmarks, published label and value, associated command, connection status, processing FPS, and each finger's world angle and image-derived angle. Present one hand with its back facing the camera. The controller logs the accepted commands and simulated state transitions. Press Ctrl+C in each active terminal to stop. Q or Esc in the preview also stops the detector.

| What to present | Preview and hand-state topic | Expected controller response |
|---|---|---|
| Empty frame at startup | `0 NO_HAND` | Stays in `READY`. |
| Only the index finger extended | `4 UNKNOWN` | Stays in `READY`. |
| Open hand for about one second | `1 OPEN_HAND` | Starts `PRINTING`. Wait for `PRINTED` before showing a fist. |
| Closed fist for about one second | `2 CLOSED_FIST` | Starts `SCANNING`. Wait for `SCANNED` before showing the rock sign. |
| Index and little fingers extended, middle and ring folded | `3 ROCK_SIGN` | Enters `COMPLETE`. |

Move the hand out of frame between commands. The controller requires a new presentation after the previous operation finishes. Save a screenshot of each recognized command gesture and compare the preview's value with pane 3. [Gesture geometry and command breakdown](docs/LEARNING_NOTES.md#phase-02-gesture-observations)

For the open-hand regression check, hold an open hand facing the camera, at approximately 45°, and sideways for one second each. Verify `1 OPEN_HAND` in the preview and `data: 1` in pane 3. Record the four angle rows if an orientation gives `4 UNKNOWN`. Then confirm fist and rock still give `2` and `3`. Restart the controller before testing the full gesture-driven sequence from `READY`.

To read a video file, pass `-p source:=/path/to/video.avi` after `--ros-args`. For a camera already available in Ubuntu, pass `-p 'source:="0"'` so ROS preserves the index as a string. `model_path` may point to a separately downloaded Hand Landmarker asset.

## Run the camera and RViz side by side

Leave the Windows MJPEG bridge running. Close the prior demo nodes in their WSL panes with Ctrl+C. From a WSL terminal with the environment above, start the detector, controller, visualizer, and saved RViz view together.

```bash
ros2 launch fabrication_visualizer fabrication_demo.launch.py
```

Place the OpenCV preview on the left and RViz on the right using your window manager. RViz opens with the saved `fabrication_demo` fixed frame and camera viewpoint. Its window position can vary with display size and WSLg window placement. The initial view shows the platform and nominal outline. An open hand starts progressive clay deposition, a fist after `PRINTED` starts the synthetic scan, and the rock sign after `SCANNED` leaves both results visible with `WORK DONE`.

To run the same components individually, use the same sourced environment in all four WSL panes and start each command once.

| Pane | Command |
|---|---|
| 1 · Controller | `ros2 run fabrication_controller fabrication_controller_node` |
| 2 · Camera detector | `ros2 run hand_detector hand_detector_node --ros-args -p show_preview:=true` |
| 3 · Visualizer | `ros2 run fabrication_visualizer fabrication_visualizer_node` |
| 4 · RViz | `rviz2 -d "$(ros2 pkg prefix --share fabrication_visualizer)/config/fabrication.rviz"` |

Use the reverse rock sign for the final command to verify the additional pose during the live run. [Launch and message breakdown](docs/LEARNING_NOTES.md#phase-03-rviz-and-launch)

## Run without a camera

Use the WSL setup above in each terminal. The ROS CLI daemon can aid terminal inspection if discovery is slow. Start it with `ros2 daemon start` in that same shell environment.

```bash
# Terminal 1
ros2 run fabrication_controller fabrication_controller_node

# Terminal 2
ros2 run hand_detector synthetic_hand_publisher --ros-args -p synthetic_state:=4

# Terminal 3
ros2 topic echo /fabrication_state std_msgs/msg/Int32 \
  --qos-durability transient_local --qos-reliability reliable
```

The detector publishes `UNKNOWN` at 10 Hz. The controller stays in `READY`. For the complete cycle, stop the detector in terminal 2 and publish each command in turn from that terminal. Let each command run for at least five messages before pressing Ctrl+C so the stability check has time to accept it.

```bash
# From READY. Wait for PRINTED before issuing the next command.
ros2 topic pub --rate 10 /hand_state std_msgs/msg/Int32 '{data: 1}'

# From PRINTED. Wait for SCANNED before issuing the next command.
ros2 topic pub --rate 10 /hand_state std_msgs/msg/Int32 '{data: 2}'

# From SCANNED. Confirm COMPLETE in terminal 3.
ros2 topic pub --rate 10 /hand_state std_msgs/msg/Int32 '{data: 3}'
```

Restart the controller to begin another cycle.

To replay the same CLI commands while watching the visualization, start the combined launch with `use_camera:=false` in place of the two individual nodes. Publish the three commands in order and wait for each automatic transition. The scene and its synthetic scan remain visible at `COMPLETE`.

## Coursework progress

| Requirement | Status |
|---|---|
| ROS 2 Humble introduction and intermediate tutorials | The [learning notes](docs/LEARNING_NOTES.md) distinguish reviewed Humble material from exercises performed on Jazzy. Full Humble tutorial completion and runtime compatibility are unverified. |
| Webcam gesture publisher with numeric output | Implemented with MediaPipe, geometric classification, a Windows MJPEG bridge, and an OpenCV preview. See the [test report](docs/TEST_REPORT.md) for what has been verified. |
| Second package that reads the published state | The independent controller subscribes to `/hand_state` and publishes `/fabrication_state`. |
| Public GitHub repository and AI development history | The [prompt history](PROMPTS.md) records briefs, decisions, and actual checks. The public release awaits approval. |
| Thesis sensing needs and the role of point clouds | [SENSING.md](SENSING.md) defines candidate measurements for ceramic connections, shrinkage, local deformation and dry-fit validation. |

Rock-sign recognition and the RViz print-and-scan workflow extend the original assignment. The visualizer generates its scan points. This demonstration establishes no physical printing, scanning, or measurement accuracy. Final verification on ROS 2 Jazzy, Ubuntu WSL 24.04.3, Python 3.12.3, MediaPipe 0.10.32, OpenCV 4.11.0 and NumPy 1.26.4 produced **51 passing tests**. [Architecture](docs/ARCHITECTURE.md) · [Test report](docs/TEST_REPORT.md)

## References

- [ROS 2 Jazzy publisher and subscriber tutorial](https://repo.test.ros2.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html)
- [MediaPipe Hand Landmarker and model](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python)
- [Course reference repository](https://github.com/Prottay-Roy-Chowdhury/ur_moveit2_servo)
- [Leo's project, a reference for loopback MJPEG and camera-free testing](https://github.com/Leonardboeker/palm-gesture-ros2)
