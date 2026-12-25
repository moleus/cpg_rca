package lsa;

import java.util.HashMap;
import java.util.Map;
import java.util.Random;

/** One injected unchecked exception per run, at a point visited by the healthy run. */
public final class Fault {
    public static final class Injected extends RuntimeException {
        Injected() { super("injected"); }
    }

    private static final Map<Integer, Integer> visits = new HashMap<>();
    private static int target = -1, left;
    public static int fired = -1;

    public static synchronized void record() { visits.clear(); target = -1; fired = -1; }

    /** choose among the points visited since record(); false if there are none */
    public static synchronized boolean arm(Random r) {
        if (visits.isEmpty()) return false;
        Integer[] ids = visits.keySet().toArray(new Integer[0]);
        java.util.Arrays.sort(ids);
        target = ids[r.nextInt(ids.length)];
        left = 1 + r.nextInt(visits.get(target));
        fired = -1;
        visits.clear();
        return true;
    }

    public static synchronized void point(int id) {
        if (target < 0) visits.merge(id, 1, Integer::sum);
        else if (id == target && fired < 0 && --left == 0) {
            fired = id;
            throw new Injected();
        }
    }
}
