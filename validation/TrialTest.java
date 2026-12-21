/** Verify the termination rules without emulating a robot. Run with java -ea. */
public class TrialTest {
    private static Trial trial() { return new Trial("test", 0, 0, 0, 0, 1, 1); }
    public static void main(String[] args) {
        Trial route = trial();
        assert route.sample(1, 3, 4, 1, 1) == null;
        assert "NAV_TRIAL,test,REACHED,2.0,10.0,0.0,0.0".equals(route.sample(2, 0, 0, 1, 1));
        try { route.sample(3, 0, 0, 1, 1); throw new AssertionError(); }
        catch (IllegalStateException expected) {}
        assert trial().sample(1, .05, 0, 1, 1) == null;
        assert trial().sample(240, .049, 0, 1, 1).contains(",REACHED,");
        assert trial().sample(240, .05, 0, 1, 1).contains(",TIMEOUT,");
        assert trial().sample(240.01, 0, 0, 1, 1).contains(",TIMEOUT,");
        assert trial().sample(1, 0, 0, 1, 1.02).contains(",CONE_MOVED,");
        try { trial().sample(1, 0, Double.NaN, 1, 1); throw new AssertionError(); }
        catch (IllegalStateException expected) {}
        System.out.println("Trial termination, distance, timing and cone checks passed");
    }
}
