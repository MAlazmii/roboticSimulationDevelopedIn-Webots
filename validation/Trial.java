/** Score sampled poses. This class is independent of the simulator. */
public final class Trial {
    private final String layout;
    private final double coneX, coneY, goalX, goalY;
    private double lastX, lastY, elapsed, distance;
    private boolean done;

    public Trial(String layout, double x, double y, double gx, double gy, double cx, double cy) {
        this.layout = layout;
        lastX = x;
        lastY = y;
        goalX = gx;
        goalY = gy;
        coneX = cx;
        coneY = cy;
    }

    /** Null means keep running. Returns one terminal CSV record per trial. */
    public String sample(double s, double x, double y, double cx, double cy) {
        if (done || !Double.isFinite(s) || s <= elapsed || !Double.isFinite(x) ||
            !Double.isFinite(y) || !Double.isFinite(cx) || !Double.isFinite(cy)) {
            throw new IllegalStateException("Invalid or out-of-order telemetry");
        }
        elapsed = s;
        distance += Math.hypot(x - lastX, y - lastY);
        lastX = x;
        lastY = y;
        double error = Math.hypot(x - goalX, y - goalY);
        double shift = Math.hypot(cx - coneX, cy - coneY);
        String status;
        if (shift > .01) status = "CONE_MOVED";
        else if (elapsed <= 240.0 && error < .05) status = "REACHED";
        else if (elapsed >= 240.0) status = "TIMEOUT";
        else return null;
        done = true;
        return "NAV_TRIAL," + layout + "," + status + "," + elapsed + "," +
               distance + "," + error + "," + shift;
    }
}
