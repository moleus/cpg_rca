package rt;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class Rt {
    static final int N = 1 << 19;
    static final long[] COUNT = new long[N];
    static final int[] TESTS = new int[N];
    static final int[] LAST = new int[N];
    static final String[] KEYS = new String[N];
    static volatile int epoch = 1;
    static int ids;
    static int started;
    static final ConcurrentHashMap<String, LongAdder> EXITS = new ConcurrentHashMap<>();
    static final ConcurrentHashMap<String, LongAdder> SKIPPED = new ConcurrentHashMap<>();
    static final ArrayList<State> STATES = new ArrayList<>();

    static boolean trace;
    static volatile boolean frozen;
    static int seq;
    static int testDepth;
    static int[] first, lastIn, lastOut, deep;
    static final java.util.HashSet<String> TARGETS = new java.util.HashSet<>();
    static final boolean[] TARGET = new boolean[N];
    static final ArrayList<Integer> CURRENT = new ArrayList<>();
    static final int[] CONTROL = new int[N];
    static int controlTests;
    static volatile boolean hit;

    public static void configure(boolean traceMode, java.util.Set<String> targets) {
        TARGETS.addAll(targets);
        if (traceMode) {
            first = new int[N];
            lastIn = new int[N];
            lastOut = new int[N];
            deep = new int[N];
            trace = true;
        }
    }

    static final class State {
        int[] stack = new int[256];
        int depth;
        long[] keys = new long[1024];
        long[] vals = new long[1024];
        int size;

        void add(long k, long n) {
            int mask = keys.length - 1;
            int i = (int) ((k * 0x9E3779B97F4A7C15L) >>> 40) & mask;
            while (vals[i] != 0 && keys[i] != k) i = (i + 1) & mask;
            if (vals[i] == 0) {
                keys[i] = k;
                vals[i] = n;
                if (++size * 2 > keys.length) grow();
            } else {
                vals[i] += n;
            }
        }

        void grow() {
            long[] k = keys, v = vals;
            keys = new long[k.length * 2];
            vals = new long[k.length * 2];
            size = 0;
            for (int i = 0; i < k.length; i++) if (v[i] != 0) add(k[i], v[i]);
        }
    }

    static final ThreadLocal<State> TL = new ThreadLocal<State>() {
        @Override
        protected State initialValue() {
            State s = new State();
            synchronized (STATES) {
                STATES.add(s);
            }
            return s;
        }
    };

    public static synchronized int register(String key) {
        if (ids >= N) return N - 1;
        KEYS[ids] = key;
        TARGET[ids] = TARGETS.contains(key);
        return ids++;
    }

    public static void enter(int id) {
        if (frozen) return;
        State s = TL.get();
        COUNT[id]++;
        int e = epoch;
        if (LAST[id] != e) {
            LAST[id] = e;
            TESTS[id]++;
            if (!TARGETS.isEmpty()) {
                synchronized (CURRENT) {
                    CURRENT.add(id);
                    if (TARGET[id]) hit = true;
                }
            }
        }
        int d = s.depth;
        if (trace) {
            int q = ++seq;
            if (first[id] == 0) first[id] = q;
            lastIn[id] = q;
            deep[id] = d;
        }
        if (d > 0) s.add(((long) s.stack[d - 1] << 32) | id, 1);
        if (d == s.stack.length) {
            if (d >= 1 << 16) return;
            s.stack = java.util.Arrays.copyOf(s.stack, d * 2);
        }
        s.stack[d] = id;
        s.depth = d + 1;
    }

    public static void exit(int id) {
        if (frozen) return;
        State s = TL.get();
        if (trace) lastOut[id] = ++seq;
        for (int i = s.depth - 1; i >= 0; i--) {
            if (s.stack[i] == id) {
                s.depth = i;
                return;
            }
        }
    }

    public static void caught(int id) {
        State s = TL.get();
        for (int i = s.depth - 1; i >= 0; i--) {
            if (s.stack[i] == id) {
                s.depth = i + 1;
                return;
            }
        }
    }

    public static void thrown(Throwable t, int id) {
        EXITS.computeIfAbsent(id + "\t" + t.getClass().getName(), k -> new LongAdder()).increment();
        exit(id);
    }

    static void flush() {
        synchronized (CURRENT) {
            if (hit) {
                for (int id : CURRENT) CONTROL[id]++;
                controlTests++;
            }
            CURRENT.clear();
            hit = false;
        }
    }

    public static void testEnter() {
        testDepth++;
    }

    public static void testExit() {
        if (--testDepth == 0 && trace) frozen = true;
    }

    public static void testStart() {
        flush();
        synchronized (STATES) {
            epoch++;
            started++;
        }
        TL.get().depth = 0;
    }

    public static void skipped(String name) {
        SKIPPED.computeIfAbsent(name, k -> new LongAdder()).increment();
    }

    public static void dump(String dir) {
        try {
            flush();
            if (started == 0 && SKIPPED.isEmpty()) {
                boolean any = false;
                for (int i = 0; i < ids && !any; i++) any = COUNT[i] > 0;
                if (!any) return;
            }
            Path p = Paths.get(dir, UUID.randomUUID() + ".tsv");
            try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(p))) {
                w.println("T\t" + started);
                for (int i = 0; i < ids; i++)
                    if (COUNT[i] > 0) w.println("N\t" + i + "\t" + KEYS[i] + "\t" + COUNT[i] + "\t" + TESTS[i]);
                synchronized (STATES) {
                    for (State s : STATES)
                        for (int i = 0; i < s.keys.length; i++)
                            if (s.vals[i] != 0) w.println("E\t" + (s.keys[i] >>> 32) + "\t" + (s.keys[i] & 0xffffffffL) + "\t" + s.vals[i]);
                }
                for (Map.Entry<String, LongAdder> e : EXITS.entrySet()) w.println("X\t" + e.getKey() + "\t" + e.getValue().sum());
                for (Map.Entry<String, LongAdder> e : SKIPPED.entrySet()) w.println("S\t" + e.getKey() + "\t" + e.getValue().sum());
                if (controlTests > 0) {
                    w.println("CT\t" + controlTests);
                    for (int i = 0; i < ids; i++) if (CONTROL[i] > 0) w.println("C\t" + i + "\t" + CONTROL[i]);
                }
                if (trace) {
                    w.println("QE\t" + seq + "\t" + frozen);
                    for (int i = 0; i < ids; i++)
                        if (first[i] > 0) w.println("Q\t" + i + "\t" + first[i] + "\t" + lastIn[i] + "\t" + lastOut[i] + "\t" + deep[i]);
                }
                w.println("END");
            }
        } catch (Throwable t) {
            t.printStackTrace();
        }
    }
}
