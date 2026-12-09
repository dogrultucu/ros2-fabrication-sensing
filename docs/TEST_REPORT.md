# Test report

## Phase 00 · Environment

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| ENV-01 | Installed Jazzy | Sourced ROS environment and ran stock Python demo nodes | ROS imports and local messages | `rclpy` and `std_msgs.msg` imported. The stock listener received seven messages. | PASS |
| ENV-02 | Windows camera access | OpenCV DirectShow, device index 0 | Read a frame and release the camera | OpenCV read one 2560 × 1440 color frame. No frame was saved. | PASS |
| ENV-03 | Windows-to-WSL loopback | Temporary localhost HTTP stream with a synthetic JPEG | WSL decodes MJPEG | WSL OpenCV decoded a 64 × 48 synthetic frame. | PASS |

## Phase 01 · Core ROS foundation

Executed on 2026-12-09 with ROS 2 Jazzy, WSL Ubuntu 24.04.3, Python 3.12.3, colcon 0.20.1, and pytest 7.4.4. ROS communication checks used local-only discovery in temporary test domains.

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| CORE-01 | Package build | `colcon build --symlink-install` | Both Python packages build and register executables | Two packages built. `ros2 pkg executables` listed both entry points. | PASS |
| CORE-02 | Automated tests | `colcon test --return-code-on-test-failure`, `colcon test-result --verbose` | The state-machine and publisher tests pass | **10 tests, 0 errors, 0 failures, 0 skipped.** | PASS |
| CORE-03 | ROS graph | Both installed nodes with `synthetic_state:=4` | Visible nodes, topics, and compatible endpoints | `ros2 node list` showed both nodes. `ros2 topic list` showed both project topics. `ros2 topic info /hand_state --verbose` showed one `Int32` publisher and one subscriber with reliable, volatile QoS. | PASS |
| CORE-04 | ROS CLI observation | Repeated synthetic `UNKNOWN` | `/hand_state` reports `4` | A local CLI retest with a temporary ROS daemon and explicit message type and reliability returned `data: 4`. | PASS |
| CORE-05 | Installed controller | An independent Python ROS publisher sent a legal sequence, interleaved with early gestures, `NO_HAND`, `UNKNOWN`, and `99` | Six valid states in order and no unintended transition | Separate observer recorded `[0, 1, 2, 3, 4, 5]` exactly. Early fist and rock gestures held across state boundaries were rejected. Value `99` logged a warning. A command in `COMPLETE` did not restart the cycle. | PASS |
| CORE-06 | Late subscriber | A new transient-local subscription created after completion | Receive the latest state | The independent late observer received retained `COMPLETE (5)`. | PASS |

### Debugging record

- The first `colcon test` selected `unittest` and found zero tests. Declaring the pytest test extra in each Python package corrected discovery.
- Fast DDS discovery under WSL was intermittent during simultaneous startup. An early graph query could be empty, and initial CLI echo attempts timed out. A separate local CLI retest with `ros2 daemon start` and explicit settings returned the data below. The temporary daemon was stopped after that retest.
- The final end-to-end process test allowed the graph to settle before attaching its observer. It used the existing Fast DDS middleware and no daemon dependency in the application.

```bash
ros2 topic echo --once --qos-reliability reliable /hand_state std_msgs/msg/Int32
# data: 4
```

End-to-end controller excerpt from the synthetic run.

```text
Fabrication state READY (simulation)
Invalid hand state 99
Rejected ROCK_SIGN in READY
Accepted OPEN_HAND
Fabrication state PRINTING (simulation)
Rejected CLOSED_FIST in PRINTING
Fabrication state PRINTED (simulation)
Accepted CLOSED_FIST
Fabrication state SCANNING (simulation)
Rejected ROCK_SIGN in SCANNING
Fabrication state SCANNED (simulation)
Accepted ROCK_SIGN
Fabrication state COMPLETE (simulation)
```

## Phase 01 manual integration test

The project author ran this test on 2026-12-09 with ROS 2 Jazzy in Ubuntu WSL2, using three Terminator panes for the controller, the ROS CLI gesture publisher, and the fabrication-state observer.

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| MANUAL-01 | Simulated fabrication cycle | Synthetic `Int32` commands `1` (open hand), `2` (closed fist), and `3` (rock sign) on `/hand_state`, issued in order after the appropriate state transitions | `0 READY → 1 PRINTING → 2 PRINTED → 3 SCANNING → 4 SCANNED → 5 COMPLETE` | `ros2 topic echo /fabrication_state` showed `0 → 1 → 2 → 3 → 4 → 5`. The controller log shows all three accepted gestures. | PASS |

The recorded observer output was `0 → 1 → 2 → 3 → 4 → 5`. The original terminal capture is retained locally because it includes workstation identifiers.

This manual result is additional to the 10 Phase 01 automated tests. All Phase 01 hand inputs were synthetic.

## Phase 02 automated and camera checks

Executed on 2026-12-09 with WSL Python 3.12.3, MediaPipe 0.10.32, OpenCV 4.11.0, NumPy 1.26.4, and Google's Hand Landmarker float16 release 1. The Windows host bridge used OpenCV 4.13.0.

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| VISION-01 | Pure classifier | Synthetic 3D landmarks for all five states, thresholds, changed orientation, and invalid geometry | Expected state for each case | **13 tests passed** using the WSL system Python before webcam integration. | PASS |
| VISION-02 | Build and regression tests | Vision build and `colcon test` | Both packages build. Existing tests and classifier tests pass. | Both packages built with the detector entry point bound to the project venv. **23 tests, 0 errors, 0 failures, 0 skipped.** | PASS |
| VISION-03 | Controlled video and ROS | 279-frame clip with blank frames and Google test images for pointing up and fist. OpenCV preview enabled in WSLg. | Landmark processing, preview, publication of `0`, `4`, `2`, and clean end of file | Detector processed all 279 frames and exited with code 0. An independent ROS subscriber received `0` 197 times, `4` 36 times, and `2` 36 times. It subscribed after playback started. | PASS |
| VISION-04 | Missing video file | Nonexistent source path | Clear error and no gesture sample | Detector reported `Video file not found` and exited with code 1. The observer received no new sample. | PASS |
| VISION-05 | Windows camera path | Real webcam through the loopback MJPEG bridge, with no command gesture presented for this check | WSL decodes JPEG frames and a ROS subscriber receives hand observations | WSL decoded 10 frames at 640 × 360. In a separate detector connection, an independent subscriber received 10 `NO_HAND (0)` samples. No frames saved. | PASS |
| VISION-06 | User-performed live gesture checks | Frontal and sideways open hand, fist, and rock sign | Front and side both give `1`. Fist gives `2` and rock gives `3`. | Author reported correct fist and rock recognition. The two provided screenshots show landmarks in both views, with frontal `4 UNKNOWN` and sideways `1 OPEN_HAND`. | FAIL on frontal open hand |

### Debugging record

- The Windows console's legacy encoding rejected the Unicode arrow in the bridge startup message. An ASCII message resolved it. The webcam also ignored the requested capture dimensions, so the bridge now downscales oversized images before encoding.
- The OpenCV wheel exposed Qt's `xcb` plugin. The `offscreen` preview attempt failed. The controlled clip then ran with WSLg and `xcb`.
- Fresh ROS test domains showed intermittent discovery, including with the stock talker and listener. The final communication checks used domain 0 and the existing CLI daemon, with a different namespace for each probe to isolate them from the project's running controller. The project keeps the same ROS topic types and controller behavior.

The video fixtures were assembled from blank frames and the MediaPipe test assets. The live camera check verified transport and a no-hand observation. [MediaPipe fixture references](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/javatests/com/google/mediapipe/tasks/vision/gesturerecognizer/GestureRecognizerTest.java)

## Phase 02 open-hand regression

The existing detector used 3D world landmarks to classify the hand and normalized image landmarks to draw it. A fresh MediaPipe analysis of the annotated frontal screenshot reproduced the same error. Its first estimated world angles were **164.5°, 153.8°, 160.3°, and 175.7°**, in index-to-little order. The middle finger fell below the 160° minimum. In the first sideways sample, all four world angles were above 160°. The screenshot replay reruns the model on the rendered images. Its angles are new estimates from those images.

The revised rule adds an open-hand corroboration check. All four aspect-corrected image angles must reach 160° and all four world angles must reach 140°. The pure geometry tests verify that a folded finger, invalid geometry, or missing hand cannot be promoted by image evidence. The fist and rock decision paths take precedence.

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| VISION-07 | Classifier regression | The two replay angle sets, unsupported borderline poses, folds, invalid values, and non-square image scaling | Correct frontal result with matching image evidence. Prior fist, rock and unknown tests still pass. | **25 classifier tests passed.** Rebuilt both packages. **35 tests passed**, with zero errors, failures, or skips. | PASS |
| VISION-08 | MediaPipe screenshot replay | 32 repeated frames per annotated screenshot and per reference image | Both open poses reliably yield `1`. Fist and index-only retain their codes. | Frontal replay improved from **0/32** to **32/32** open. Sideways improved from **31/32** to **32/32**. Fist stayed at **32/32 CLOSED_FIST** and index-only stayed at **32/32 UNKNOWN**. Rendered and inspected a diagnostic preview using the reference fist. | PASS |
| VISION-09 | Installed detector and ROS | Temporary 302-frame clip with the two screenshot poses, reference fist and index-only images, and blank breaks | Both open poses yield `1` on ROS, with `2`, `4`, and `0` for the other sections, then a clean exit | The namespaced detector processed all 302 frames and exited with code 0. An independent subscriber saw `0 → 1 → 0 → 1 → 0 → 2 → 0 → 4 → 0`, including 60 open-hand messages. | PASS |
| VISION-10 | User-performed live recognition | Webcam poses after the open-hand fix | Preview and ROS agree on gesture codes | The author reported success and supplied the [face-blurred live recording](media/phase-02-live-gesture-demo.mp4). It shows values `0` through `4`, including frontal open hand with a borderline world-angle estimate. | PASS for live recognition |
| VISION-11 | Reverse rock regression | Live diagnostic values `(163.7, 105.2, 116.3, 163.9)°` in world coordinates and `(173.3, 32.2, 25.7, 164.2)°` from image coordinates | Borderline ring finger is recognized when the full pattern agrees. Unsupported poses stay unchanged. | Exact screenshot angle values produce `ROCK_SIGN (3)`. Five new cases passed, bringing the two-package suite to 40 passing tests. | PASS |
| VISION-12 | Borderline reverse rock live check | Reverse rock pose with a world-angle estimate between 110° and 120° | Preview and observer show `3` through the corroboration path | The final live screenshot shows rock and `WORK DONE`. Its two folded world angles already satisfy the primary rule, so it leaves the borderline fallback covered by VISION-11. | Automated coverage only |

### Phase 02 live video evidence

The user's 26.20-second recording shows `OPEN_HAND (1)` at 3.47 s, `ROCK_SIGN (3)` at 6.97 s, and `CLOSED_FIST (2)` at 12.20 s. The preview and terminal show gesture output on `/hand_state`. The command label beside the rock gesture describes the requested action. A webcam-driven `/fabrication_state` trace reaching state 5 is a separate test.

The public copy retains the original resolution and all 786 frames. One face was located in every source frame and obscured throughout. The final frames were scanned again and sampled visually. The public copy contains video only. [Live recognition video](media/phase-02-live-gesture-demo.mp4)

The reverse rock diagnosis comes from the live preview's displayed angles. A fresh detection on the annotated still did not reacquire the hand, so the exact displayed measurements were used for the regression.

## Phase 03 visualizer and ROS integration

| Test ID | Component | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| RVIZ-01 | Three-package build and automated tests | `colcon build --symlink-install` and `colcon test` | All packages build and previous gesture and controller tests pass. Geometry, frame and progress checks pass. | Three packages built. **51 tests passed**, with zero errors, failures, or skips. | PASS |
| RVIZ-02 | Independent controller, visualizer and RViz nodes | ROS fake gestures `0`, `4`, `99`, early commands held across boundaries, and ordered stable commands | Exact state sequence. The path, scan, and markers update progressively. Invalid commands do not start an operation. | Observed `[0, 1, 2, 3, 4, 5]` with 185 monotonic progress samples and 101 distinct print and 80 distinct scan sizes. All markers used `fabrication_demo`. A late subscriber received the final array with 686 toolpath and 864 synthetic scan points. | PASS |
| RVIZ-03 | Combined launch | `ros2 launch fabrication_visualizer fabrication_demo.launch.py use_camera:=false` in a separate namespace | Launch installs and starts controller, visualizer and RViz. Simulated cycle reaches `WORK DONE`. Ctrl+C shuts down all three. | Launched all three processes and observed the full cycle. A repeated process-group interrupt shut down all three cleanly after the cleanup fix. | PASS |
| RVIZ-04 | User-performed live webcam to RViz | No hand, open hand, fist, and rock sign on the webcam | Matching preview and RViz state, ending in `WORK DONE` | The author's screenshots show [0 READY](media/phase-03-ready.png), [1 PRINTING at 72%](media/phase-03-printing.png), [2 SCANNING at 52%](media/phase-03-scanning.png), and [3 WORK DONE](media/phase-03-complete.png). | PASS |

During the window check, the text markers needed explicit space widths for the installed RViz renderer. The demo frame also needed to be present in TF. The updated view showed the scanning stage and its percentage, then `WORK DONE` with the printed geometry and synthetic points still visible. The final window displayed `SIMULATED PRINT / SYNTHETIC SCAN` above the component.

## Final release review

The final Jazzy rebuild on 2026-12-09 finished all three packages. Executed `colcon build --symlink-install --build-base build/vision --install-base install/vision`, sourced the overlay, ran `colcon test --build-base build/vision --install-base install/vision --return-code-on-test-failure`, and inspected `colcon test-result --test-result-base build/vision --verbose`. The build and tests used the project virtual environment's Python to invoke colcon. Result **51 tests, 0 errors, 0 failures, 0 skipped**.

Reviewed package layout, Python imports, publisher/subscriber boundaries, the state and gesture contracts, progress synchronization, and launch/interrupt handling. The technical behavior remains frozen at the verified implementation. The media review used the four author-supplied live captures and the separately recorded 786-frame gesture video. A continuous webcam-to-RViz video is optional future evidence. To capture it, start screen recording with both application windows visible, run one full cycle, and redact faces and local identifiers before sharing.
