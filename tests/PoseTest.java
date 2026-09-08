public final class PoseTest {
  private static final double EPSILON = 1e-12;

  private static void assertClose(double expected, double actual) {
    if (!Double.isFinite(actual) || Math.abs(expected - actual) > EPSILON) {
      throw new AssertionError("expected " + expected + ", got " + actual);
    }
  }

  private static void expectNonFiniteRejected(double value) {
    try {
      new Pose(0.0, 0.0, value);
      throw new AssertionError("non-finite heading was accepted");
    } catch (IllegalArgumentException expected) {
      // Expected.
    }
  }

  public static void main(String[] args) {
    assertClose(0.0, new Pose(0.0, 0.0, 10.0 * Math.PI).getTheta());
    assertClose(-Math.PI / 2.0, new Pose(0.0, 0.0, 7.5 * Math.PI).getTheta());
    assertClose(Math.PI, new Pose(0.0, 0.0, Math.PI).getTheta());
    assertClose(-Math.PI, new Pose(0.0, 0.0, -Math.PI).getTheta());

    Pose pose = new Pose();
    pose.setTheta(-10.0 * Math.PI);
    assertClose(0.0, pose.getTheta());
    pose.setPosition(1.0, 2.0, 9.0 * Math.PI / 2.0);
    assertClose(Math.PI / 2.0, pose.getTheta());

    pose.setTheta(Math.PI - 0.1);
    assertClose(0.2, pose.getDeltaTheta(-Math.PI + 0.1));
    pose.setTheta(-Math.PI + 0.1);
    assertClose(-0.2, pose.getDeltaTheta(Math.PI - 0.1));
    pose.setTheta(0.0);
    assertClose(0.0, pose.getDeltaTheta(20.0 * Math.PI));

    expectNonFiniteRejected(Double.NaN);
    expectNonFiniteRejected(Double.POSITIVE_INFINITY);
    expectNonFiniteRejected(Double.NEGATIVE_INFINITY);
    try {
      pose.getDeltaTheta(Double.NaN);
      throw new AssertionError("non-finite target heading was accepted");
    } catch (IllegalArgumentException expected) {
      // Expected.
    }
  }
}
