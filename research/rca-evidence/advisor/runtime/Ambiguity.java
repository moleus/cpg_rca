import java.util.HashMap;
import java.util.Map;
import probe.Tap;

/** Count opposite-outcome input pairs with identical observations before intervention. */
final class Ambiguity {
    record Observation(long lines, int visits, int value, String path, int context) {}
    static String active;
    static final Map<Observation, int[]> strata = new HashMap<>();

    static void add(String issue, int value, boolean ok) {
        if (!issue.equals(active)) {
            if (active != null) flush();
            active = issue;
        }
        // All visited source lines for each of the four focal methods fit in a 64-line range.
        long mask = 0;
        int first = Tap.lines.nextSetBit(0);
        Matrix.require(first >= 0 && Tap.lines.length() - first <= 64, "Line range");
        for (int line = first; line >= 0; line = Tap.lines.nextSetBit(line + 1)) mask |= 1L << (line % 64);
        int context = switch (issue) {
            case Matrix.CASSANDRA -> Tap.x;       // hasRemaining
            case Matrix.HBASE -> Tap.y;           // latest update, or first backwards update
            case Matrix.OZONE -> Tap.y;           // non-ASCII
            case Matrix.NIFI -> Tap.y;            // number of partitions
            default -> throw new AssertionError();
        };
        var obs = new Observation(mask, Tap.visits, value, Tap.path, context);
        strata.computeIfAbsent(obs, k -> new int[2])[Matrix.bit(ok)]++;
    }

    static void flush() {
        for (String view : new String[]{"lines", "lines_visits", "output", "output_lines",
                "output_lines_visits", "output_lines_visits_path", "output_context"}) {
            Map<Observation, int[]> groups = new HashMap<>();
            for (var entry : strata.entrySet()) {
                var obs = entry.getKey();
                var key = new Observation(view.contains("lines") ? obs.lines : 0L,
                        view.contains("visits") ? obs.visits : 0,
                        view.contains("output") ? obs.value : 0,
                        view.contains("path") ? obs.path : "",
                        view.contains("context") ? obs.context : 0);
                int[] cells = groups.computeIfAbsent(key, k -> new int[2]);
                cells[0] += entry.getValue()[0];
                cells[1] += entry.getValue()[1];
            }
            int mixed = 0, leastErrors = 0, failed = 0, passed = 0;
            long collisions = 0;
            for (int[] cells : groups.values()) {
                failed += cells[0];
                passed += cells[1];
                collisions += (long) cells[0] * cells[1];
                mixed += Matrix.bit(cells[0] > 0 && cells[1] > 0);
                leastErrors += Math.min(cells[0], cells[1]);
            }
            System.out.printf("ambiguity,%s,%s,%d,%d,%d,%d,%d,%d,%d%n", active, view, failed,
                    passed, groups.size(), mixed, leastErrors, collisions, (long) failed * passed);
        }
        strata.clear();
    }
}
