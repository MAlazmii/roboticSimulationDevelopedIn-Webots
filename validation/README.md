# Three Webots navigation trials

**Status on 21 December 2026** — No simulator run, recorded clip or completion rate yet. These tests measure whether the controller can reach the goal unaided. Only the simulator can supply progress and collision data.

## Reproduce on Linux

Use an LF checkout with the controller and world from the [source revision](https://github.com/MAlazmii/roboticSimulationDevelopedIn-Webots/tree/0738ce667cb8eb798dee73050f098bd80a9f81ef). Keep the output directory outside it. The generator checks all four Java sources and the world by SHA-256 before preparing disposable projects. The existing navigation algorithm and credit to Terry Payne stay intact.

Use Python 3.10+, a 64-bit JDK, [Webots R2022b](https://github.com/cyberbotics/webots/releases/tag/R2022b) with Java support, Xvfb, xauth, software OpenGL, FFprobe and FFmpeg with drawtext and libx264. The world uses the release's official external PROTOs. Its first launch requires access to those assets or the corresponding local cache.

From this directory, run the following with actual paths. Use a new output location for each invocation. Preparing layouts alone requires only Python and the source checkout.

```sh
python3 -B -m unittest -v test_runner
classes=$(mktemp -d)
javac -d "$classes" Trial.java TrialTest.java
java -ea -cp "$classes" TrialTest

python3 -B run.py /path/to/checkout /tmp/navigation-prepare --prepare-only
python3 -B run.py /path/to/checkout /tmp/navigation-run --webots-home /usr/local/webots
```

The run command compiles each controller against the actual SDK and starts one rendered real-time simulator in an isolated virtual display per layout. The overhead camera is raised and centred for 16:9 recording. Project settings hide the display and camera overlays while retaining active sensors. The robot starts at (−4.5, 3.0) and targets (2.74859, −3.25946). Only the cone position differs between layouts.

| Layout | Cone x (m) | Cone y (m) |
| --- | ---: | ---: |
| Original | −5.74141 | 3.87054 |
| Departure | −4.05 | 2.61 |
| Approach | 2.15 | −2.75 |

## Evidence and limits

- A horizontal cone shift over 0.01 m terminates the trial as CONE_MOVED. Otherwise, reaching strictly within 0.05 m by 240 simulated seconds counts as REACHED. Remaining attempts end as TIMEOUT. Both non-goal outcomes count in the denominator. The maximum wall time per simulator process is 20 minutes, including encoding.
- Each layout keeps build and simulator logs, the complete trial.mp4 at normal speed and a trace.csv containing one pose per step. Python checks consecutive samples, recalculates status, duration, path length, goal error and cone displacement, and compares them with the controller output. FFprobe checks dimensions and duration. FFmpeg checks decoding.
- results.json requires all three validated runs. A separate preview.mp4 presents all three trials in order at 12× with the layout, outcome and time. If preview encoding fails, the full recordings and score remain available. Review the full videos for framing and interventions before sharing. One observation per layout describes these trials only.
- Eleven Python tests and the Java termination test passed locally. All three disposable projects were generated from the pinned checkout and compiled against temporary Java API stubs for syntax checks. A build with the actual SDK, Xvfb rendering, video encoding and real navigation remain unverified. Failed or partial runs are never interpreted as completion rates.

The [Supervisor recording API](https://github.com/cyberbotics/webots/blob/R2022b/docs/reference/supervisor.md), [Java support](https://github.com/cyberbotics/webots/blob/R2022b/docs/guide/using-java.md) and [launch options](https://github.com/cyberbotics/webots/blob/R2022b/docs/guide/starting-webots.md) were checked against R2022b.
