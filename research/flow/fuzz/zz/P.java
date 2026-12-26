package zz;

import java.util.BitSet;

/** Probes of a generated program: the active mark gives another value, the methods that run are noted, the number of steps is limited. */
public final class P {
    public static final class Stop extends Error {
        Stop() {
            super("limit of steps", null, false, false);
        }
    }

    private static int active, way, base, baseWay, how;
    private static long steps, limit;
    private static boolean hit, stopped;
    private static int machine;
    private static final java.util.Set<String> MACHINE = java.util.Set.of("ArithmeticException", "NullPointerException", "ArrayIndexOutOfBoundsException", "ClassCastException",
            "NegativeArraySizeException", "ArrayStoreException");
    private static BitSet ran = new BitSet();

    /** from, fromWay: a change that is a part of the program for this run, so one text gives several programs. */
    public static synchronized void reset(int from, int fromWay, int mark, int markWay, long most) {
        base = from;
        baseWay = fromWay;
        active = mark;
        way = markWay;
        limit = most;
        steps = 0;
        hit = stopped = false;
        machine = 0;
        ran = new BitSet();
    }

    /** An exception was caught. Does the machine or the library throw it, not a throw statement of the program? */
    public static void caught(Throwable e) {
        StackTraceElement[] at = e.getStackTrace();
        if (MACHINE.contains(e.getClass().getSimpleName()) || at.length > 0 && at[0].getModuleName() != null && at[0].getModuleName().startsWith("java.")) {
            machine++;
        }
    }

    public static int machine() {
        return machine;
    }

    public static long steps() {
        return steps;
    }

    public static boolean hit() {
        return hit;
    }

    public static boolean stopped() {
        return stopped;
    }

    public static BitSet ran() {
        return ran;
    }

    private static boolean now(int k) {
        if (k == active) {
            hit = true;
            how = way;
            return true;
        }
        how = baseWay;
        return k == base;
    }

    public static void step() {
        if (++steps > limit) {
            stopped = true;
            throw new Stop();
        }
    }

    public static void enter(int k) {
        synchronized (P.class) {
            ran.set(k);
        }
        step();
    }

    public static <T> T init(int k, T v) {
        enter(k);
        return v;
    }

    public static int init(int k, int v) {
        enter(k);
        return v;
    }

    public static char init(int k, char v) {
        enter(k);
        return v;
    }

    public static int i(int k, int v) {
        return now(k) ? how == 0 ? v + 1 : how == 1 ? v * 2 + 11 : -v - 7 : v;
    }

    public static long j(int k, long v) {
        return now(k) ? how == 0 ? v + 1 : how == 1 ? v * 2 + 11 : -v - 7 : v;
    }

    public static double d(int k, double v) {
        return now(k) ? how == 0 ? v + 1 : how == 1 ? v * 2 + 11 : -v - 7 : v;
    }

    public static char c(int k, char v) {
        return now(k) ? (char) (how == 0 ? v + 1 : how == 1 ? v ^ 32 : 'q') : v;
    }

    public static boolean z(int k, boolean v) {
        return now(k) ? !v : v;
    }

    /* A boxed value stays boxed: with the primitive result the compiler would choose another overload than without the probe. */
    public static Integer i(int k, Integer v) {
        return now(k) && v != null ? (Integer) i(k, (int) v) : v;
    }

    public static Long j(int k, Long v) {
        return now(k) && v != null ? (Long) j(k, (long) v) : v;
    }

    public static Double d(int k, Double v) {
        return now(k) && v != null ? (Double) d(k, (double) v) : v;
    }

    public static Character c(int k, Character v) {
        return now(k) && v != null ? (Character) c(k, (char) v) : v;
    }

    public static Boolean z(int k, Boolean v) {
        return now(k) && v != null ? (Boolean) z(k, (boolean) v) : v;
    }

    public static String s(int k, String v) {
        return now(k) ? how == 0 ? v + "~" : how == 1 ? "" : "#" + v : v;
    }

    /** An object: the change is null. */
    public static <T> T o(int k, T v) {
        return now(k) ? null : v;
    }

    /** if (zz.P.on(k)) statement: the change is a deleted statement. */
    public static boolean on(int k) {
        return !now(k);
    }
}
