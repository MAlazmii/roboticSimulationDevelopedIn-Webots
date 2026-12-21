import com.cyberbotics.webots.controller.Supervisor;
import java.io.File;
import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;

/** Native Webots recording only. Save the complete observations for independent scoring. */
public final class Recorder {
    private final Supervisor robot;
    private final int step;
    private final String layout;
    private final PrintWriter telemetry;

    public Recorder(Supervisor robot, int step, String layout) throws IOException {
        this.robot = robot;
        this.step = step;
        this.layout = layout;
        File root = new File(System.getenv("NAV_OUTPUT")).getCanonicalFile();
        File video = new File(root, "trial.mp4");
        if (!root.isDirectory() || video.exists() || !robot.movieIsReady() ||
                robot.getSelf() == null || robot.getTime() != 0.0 || step <= 0)
            throw new IllegalStateException("Trial requires fresh simulator and files");
        telemetry = new PrintWriter(Files.newBufferedWriter(new File(root, "trace.csv").toPath(),
                StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW));
        telemetry.println("step_ms,elapsed_s,x_m,y_m,cone_x_m,cone_y_m");
        robot.movieStartRecording(video.getAbsolutePath(), 960, 540, 0, 80, 1, false);
    }

    public void sample(double t, double x, double y, double cx, double cy) {
        telemetry.println(step + "," + t + "," + x + "," + y + "," + cx + "," + cy);
    }

    private void tick() {
        if (robot.step(step) == -1) throw new IllegalStateException("Simulation ended early");
    }

    public void finish(String result) {
        telemetry.close();
        if (telemetry.checkError()) throw new IllegalStateException("Lost telemetry");
        tick(); // Apply the stop command before closing the movie.
        robot.movieStopRecording();
        long deadline = System.nanoTime() + 300_000_000_000L;
        do {
            if (System.nanoTime() > deadline) throw new IllegalStateException("Encoder timeout");
            tick();
        } while (!robot.movieIsReady());
        if (robot.movieFailed()) throw new IllegalStateException("Movie recording failed");
        System.out.println(result);
        System.out.println("NAV_VIDEO_OK," + layout);
        System.out.flush();
        robot.simulationQuit(0);
        robot.step(step);
    }
}
