package probe;

import java.util.BitSet;
import java.util.stream.Collectors;

/** One single-threaded trial. Observation is passive unless intervene is set. */
public final class Tap {
    public static boolean intervene;
    public static final BitSet lines = new BitSet(512);
    public static int visits, updates, event, context, x, y, raw, changed;
    public static String path;
    public static boolean hit;
    private static int previous;
    public static boolean trace;
    public static int bulkCalls, bulkBytes;
    public static final StringBuilder calls = new StringBuilder();

    public static void enter(String method, int line) {
        if (trace) {
            // The total for repeated reads is in bulkCalls. Keep only the first entry.
            if (method.equals("read_bulk") && bulkCalls > 0) return;
            if (calls.length() > 0) calls.append('|');
            calls.append(method).append('@').append(line);
        }
    }

    public static int bulk(int n, int line) {
        bulkCalls++;
        bulkBytes += n;
        return n;
    }

    public static void reset(boolean action) {
        intervene = action;
        visits = updates = event = context = x = y = raw = changed = previous = 0;
        hit = false;
        lines.clear();
        bulkCalls = bulkBytes = 0;
        calls.setLength(0);
        path = "";
    }

    public static String executed() {
        return lines.stream().mapToObj(Integer::toString).collect(Collectors.joining("|"));
    }

    public static void cover(int line) {
        lines.set(line);
        visits++;
    }

    // Before the next array access, retain the first non-monotone counter change.
    public static int counter(int next, int line) {
        updates++;
        if (!hit) {
            path = "increment";
            context = line;
            x = previous;
            y = next;
            event = line;
            raw = next;
        }
        hit |= next < previous;
        if (intervene && next < previous) {
            changed++;
            next = previous + 1;
        }
        previous = next;
        return next;
    }

    // Distinguish reading a real byte from returning -1 on an empty buffer.
    public static boolean remaining(boolean yes, int line) {
        context = line;
        x = yes ? 1 : 0;
        path = yes ? "has_byte" : "empty";
        return yes;
    }

    public static int consumed(int value, int line) {
        updates++;
        y = value;
        return value;
    }

    public static int streamResult(int value, int line) {
        event = line;
        raw = value;
        hit = x == 1 && value < 0;
        if (intervene && hit) {
            changed++;
            return value & 255;
        }
        return value;
    }

    // Which Unicode predicate actually returned true in the old implementation?
    public static boolean classification(boolean result, int kind, int line) {
        if (updates == 0 && result) {
            path = kind == 1 ? "lowercase" : "digit";
            context = line;
        }
        return result;
    }

    public static boolean supported(boolean value, char c, int line) {
        // Name examples put the character under study first, followed by ASCII.
        if (updates++ == 0) {
            if (path.isEmpty()) path = "other";
            x = c;
            y = c > 127 ? 1 : 0;
            event = line;
            raw = value ? 1 : 0;
        }
        hit |= value && c > 127;
        if (intervene && value && c > 127) {
            changed++;
            return false;
        }
        return value;
    }

    public static int draw(int value, int bounded, int line) {
        path = bounded == 1 ? "bounded" : "unbounded";
        context = line;
        updates++;
        return value;
    }

    public static int index(int value, int partitions, int line) {
        x = value;
        y = partitions;
        event = line;
        raw = value;
        hit = value < 0 || value >= partitions;
        if (intervene && hit) {
            changed++;
            // A legal index, deliberately a different allocation policy from the patch.
            return Math.floorMod(value, partitions);
        }
        return value;
    }
}
