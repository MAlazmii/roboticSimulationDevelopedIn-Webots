"""Prepare and verify Webots R2022b runs in new directories. Python 3.10+."""
import argparse
import csv
import hashlib
import json
import math
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys

from webots_trials import LAYOUTS, LOOP, prepare, replace_once, summarize

HERE = Path(__file__).resolve().parent
CTRL = Path("controllers/MyLab5Controller")
REV = "0738ce667cb8eb798dee73050f098bd80a9f81ef"
SOURCES = {
    CTRL / "MyLab5Controller.java": "f61acc97b6eff5397ed795f24352d6e4c06aad2531ce84477625bd8f8f203fee",
    CTRL / "PioneerNav2.java": "dc56b3e37b75a768c5ff0ceed162e01f3b7363ddc2f68d0d765d9a9170fb1fe7",
    CTRL / "PioneerProxSensors1.java": "3f53abce7499115008f795c3d1cb4266510183c8e718a8934c079514192b85a2",
    CTRL / "Pose.java": "d8c64bb488d2d9a0aecd22af759bb889495e3b39e4efac82e8b4a0035b10daa3",
    Path("worlds/bugworld23.wbt"): "02d674c2c1e1a993f0ba3e8d942aff6dfe24ea9ae56970e5c21be6c109a003c4",
}
FIELDS = ["step_ms", "elapsed_s", "x_m", "y_m", "cone_x_m", "cone_y_m"]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for block in iter(lambda: fp.read(131072), b""):
            h.update(block)
    return h.hexdigest()


def make(source, dest):
    for name, checksum in SOURCES.items():
        if digest(source / name) != checksum:
            raise ValueError(f"Expected the LF checkout at {REV} for {name}")
    prepare(source, dest)
    for name in LAYOUTS:
        # Reframe the existing camera for widescreen capture. No collision geometry changes.
        world = dest / name / "worlds/trial.wbt"
        world.write_text(replace_once(world.read_text(),
            "position -0.3613438617712015 1.1724639108732144 14.597597256697693",
            "position 0 0.66 22"))
        # R2022b displays the 500 x 500 sensor panel and camera over the arena.
        # Hide their overlays in this project only, leaving both devices enabled.
        world.with_name(".trial.wbproj").write_text(
            "Webots Project File version R2022b\n"
            "consoles: Console:All:All\n"
            "renderingDevicePerspectives: Pioneer 3-DX:camera;0;1;0;0\n"
            "renderingDevicePerspectives: Pioneer 3-DX:sensor_display;0;1;0;0\n")
        folder = dest / name / CTRL
        shutil.copyfile(HERE / "Recorder.java", folder / "Recorder.java")
        main = folder / "MyLab5Controller.java"
        code = main.read_text()
        code = replace_once(code, "main(String[] args) {", "main(String[] args) throws java.io.IOException {")
        code = replace_once(code, LOOP, f'    Recorder record = new Recorder(robot, timeStep, "{name}");\n' + LOOP)
        code = replace_once(code, "      String terminal = trial.sample(",
                            "      record.sample(robot.getTime() - start_time, robot_pose.getX(), "
                            "robot_pose.getY(), conePosition[0], conePosition[1]);\n"
                            "      String terminal = trial.sample(")
        code = replace_once(code, "System.out.println(terminal);\n        break;",
                            "record.finish(terminal);\n        return;")
        main.write_text(code)


def trace_score(path, name):
    """Require consecutive observations and reconstruct first terminal event in Python."""
    px, py = -4.5, 3.0
    x0, y0 = LAYOUTS[name]
    length, end = 0.0, None
    with path.open(newline="") as fp:
        rows = csv.reader(fp)
        if next(rows, None) != FIELDS:
            raise ValueError("Wrong trace header")
        for n, row in enumerate(rows, 1):
            if end is not None:
                raise ValueError("Samples after terminal event")
            step, t, x, y, cx, cy = map(float, row)
            if not all(map(math.isfinite, [step, t, x, y, cx, cy])):
                raise ValueError("Invalid telemetry")
            # Unmodified WorldInfo uses the R2022b default of 32 ms.
            if step != 32 or abs(t - n * 0.032) > 1e-6:
                raise ValueError("Missing or inconsistent time step")
            length += math.hypot(x - px, y - py)
            px, py = x, y
            offset = math.hypot(cx - x0, cy - y0)
            gap = math.hypot(x - 2.74859, y + 3.25946)
            status = ("CONE_MOVED" if offset > 0.01 else "REACHED" if t <= 240 and gap < 0.05
                      else "TIMEOUT" if t >= 240 else None)
            if status:
                end = dict(status=status, seconds=t, sampled_path_m=length,
                           final_error_m=gap, cone_shift_m=offset)
    if end is None:
        raise ValueError("Missing terminal sample")
    return end


def compare(root, name):
    lines = (root / "console.log").read_text(errors="replace").splitlines()
    if sum(f"NAV_VIDEO_OK,{name}" in line for line in lines) != 1:
        raise ValueError("Expected one successful video completion marker")
    if any(re.search(r"(?i)\b(?:error|fatal):", line) or "Exception in thread" in line for line in lines):
        raise ValueError("Simulator or controller error, inspect console.log")
    observed = summarize(lines)["terminal_records"]
    expected = trace_score(root / "trace.csv", name)
    if set(observed) != {name} or expected["status"] != observed[name]["status"]:
        raise ValueError("Wrong layout or outcome")
    for k in ["seconds", "sampled_path_m", "final_error_m", "cone_shift_m"]:
        if not math.isclose(observed[name][k], expected[k], abs_tol=1e-7):
            raise ValueError("Telemetry and result disagree on " + k)
    return expected


def bounded(cmd, directory, log, timeout):
    """Contain the new Xvfb/Webots process group and its child controllers."""
    env = dict(os.environ, NAV_OUTPUT=str(directory), LIBGL_ALWAYS_SOFTWARE="1",
               QT_QPA_PLATFORM="xcb", QT_SCALE_FACTOR="1", QT_AUTO_SCREEN_SCALE_FACTOR="0")
    with (directory / log).open("x") as fp:
        with subprocess.Popen(cmd, cwd=directory, stdout=fp, stderr=subprocess.STDOUT,
                              env=env, start_new_session=True) as proc:
            try:
                rc = proc.wait(timeout=timeout)
            except BaseException:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise
    if rc:
        raise RuntimeError(f"Exit {rc}, see {directory.name}/{log}")


def movie(path, seconds):
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,duration", "-of", "json", str(path)], timeout=15)
    stream, = json.loads(raw)["streams"]
    duration = float(stream["duration"])
    if ((stream["width"], stream["height"]) != (960, 540) or not math.isfinite(duration)
            or duration <= 0 or abs(duration - seconds) > max(0.25, seconds * 0.015)):
        raise ValueError("Missing, resized or incomplete recording")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                    "-f", "null", "-"], timeout=300, check=True)
    return dict(duration_s=duration, sha256=digest(path))


def preview_filters(records):
    parts = []
    tracks = []
    for i, (name, rec) in enumerate(records.items()):
        label = f"{name.title()}   |   {rec['status']}   |   {rec['seconds']:.2f} s   |   12x playback"
        parts.append(f"[{i}:v]setpts=(PTS-STARTPTS)/12,fps=25,format=yuv420p,"
                     f"drawtext=text='{label}':fontcolor=white:fontsize=23:box=1:"
                     f"boxcolor=black@0.75:boxborderw=9:x=18:y=18,setsar=1[v{i}]")
        tracks.append(f"[v{i}]")
    return ";".join(parts + ["".join(tracks) + "concat=n=3:v=1:a=0[out]"])


def execute(source, dest, home):
    if sys.platform != "linux":
        raise SystemExit("Use Linux with Webots R2022b, Xvfb, a JDK and FFmpeg. --prepare-only is portable.")
    exe, jar = home / "webots", home / "lib/controller/java/Controller.jar"
    if not exe.is_file() or not jar.is_file() or (home / "resources/version.txt").read_text().strip() != "R2022b":
        raise SystemExit("The selected Webots installation must be R2022b with its Java SDK")
    for tool in ["javac", "java", "xvfb-run", "xauth", "ffmpeg", "ffprobe"]:
        if not shutil.which(tool):
            raise SystemExit(f"Missing prerequisite: {tool}")
    if "drawtext" not in subprocess.check_output(["ffmpeg", "-filters"], stderr=subprocess.STDOUT,
                                                  text=True, timeout=15):
        raise SystemExit("FFmpeg with drawtext is required")
    if "libx264" not in subprocess.check_output(["ffmpeg", "-encoders"], stderr=subprocess.STDOUT,
                                                 text=True, timeout=15):
        raise SystemExit("FFmpeg with libx264 is required")
    make(source, dest)
    runs = {}
    for name in LAYOUTS:
        d = dest / name
        sources = sorted(str(p) for p in (d / CTRL).glob("*.java"))
        bounded(["javac", "-encoding", "UTF-8", "-cp", str(jar), *sources], d, "build.log", 90)
        bounded(["xvfb-run", "-a", "-s", "-screen 0 1600x900x24", str(exe), "--batch",
                 "--mode=realtime", "--stdout", "--stderr", str(d / "worlds/trial.wbt")],
                d, "console.log", 1200)
        row = compare(d, name)
        row["movie"] = movie(d / "trial.mp4", row["seconds"])
        row["trace_sha256"] = digest(d / "trace.csv")
        row["world_sha256"] = digest(d / "worlds/trial.wbt")
        runs[name] = row
    goals = sum(r["status"] == "REACHED" for r in runs.values())
    report = dict(source_commit=REV, simulator="R2022b", records=runs, reached=goals,
                  complete=len(runs), fraction=goals / len(LAYOUTS), human_video_review="pending")
    (dest / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    inputs = [arg for name in LAYOUTS for arg in ["-i", f"{name}/trial.mp4"]]
    bounded(["ffmpeg", "-v", "error", "-n", *inputs, "-filter_complex", preview_filters(runs),
             "-map", "[out]", "-an", "-c:v", "libx264", "-crf", "18",
             "-movflags", "+faststart", "preview.mp4"], dest, "preview.log", 300)
    movie(dest / "preview.mp4", sum(row["seconds"] for row in runs.values()) / 12)
    print(f"{goals} of {len(runs)} reached. Review the uncut recordings before sharing the preview.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("new_output", type=Path)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--webots-home", type=Path, default=Path("/usr/local/webots"))
    args = ap.parse_args()
    src, dst = args.source.resolve(), args.new_output.resolve()
    if args.prepare_only:
        make(src, dst)
    else:
        execute(src, dst, args.webots_home.resolve())
