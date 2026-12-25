package rt;

import java.io.PrintWriter;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.IdentityHashMap;
import java.util.Map;

/** What the instrumented classes call. Numbers of places come from the table that Instrument writes. */
public final class Rt {
    public static volatile boolean on = true;

    // ---------- pairs ----------
    static final class Pairs {
        volatile long[] table = new long[1 << 14];
        int size;

        void add(long k) {
            long[] t = table;
            int mask = t.length - 1, i = slot(k) & mask;
            while (true) {
                long x = t[i];
                if (x == k) return;
                if (x == 0) break;
                i = (i + 1) & mask;
            }
            insert(k);
        }

        static int slot(long k) {
            return (int) ((k * 0x9E3779B97F4A7C15L) >>> 33);
        }

        synchronized void insert(long k) {
            long[] t = table;
            if (put(t, k) && ++size * 2 > t.length) {
                long[] n = new long[t.length * 2];
                for (long x : t) if (x != 0) put(n, x);
                table = n;
            }
        }

        static boolean put(long[] t, long k) {
            int mask = t.length - 1, i = slot(k) & mask;
            while (t[i] != 0) {
                if (t[i] == k) return false;
                i = (i + 1) & mask;
            }
            t[i] = k;
            return true;
        }
    }

    static final Pairs DATA = new Pairs(), CALLS = new Pairs();

    // ---------- calls ----------
    static final class Frames {
        int[] base = new int[256], at = new int[256];
        int depth;
    }

    static final ThreadLocal<Frames> TL = new ThreadLocal<Frames>() {
        @Override
        protected Frames initialValue() {
            return new Frames();
        }
    };

    public static void enter(int id) {
        if (!on) return;
        Frames s = TL.get();
        int d = s.depth;
        CALLS.add(((long) (d > 0 ? s.at[d - 1] : 0) << 32) | id);
        if (d == s.base.length) {
            if (d >= 1 << 16) return;
            s.base = Arrays.copyOf(s.base, d * 2);
            s.at = Arrays.copyOf(s.at, d * 2);
        }
        s.base[d] = s.at[d] = id;
        s.depth = d + 1;
    }

    /** A constructor or static initializer goes on to the code of another line, which can belong to another field initializer. */
    public static void move(int id, int line) {
        if (!on) return;
        Frames s = TL.get();
        int i = find(s, id);
        if (i >= 0) {
            s.at[i] = line;
            CALLS.add(((long) line << 32) | line);
        }
    }

    public static void exit(int id) {
        if (!on) return;
        Frames s = TL.get();
        int i = find(s, id);
        if (i >= 0) s.depth = i;
    }

    public static void caught(int id) {
        if (!on) return;
        Frames s = TL.get();
        int i = find(s, id);
        if (i >= 0) s.depth = i + 1;
    }

    static int find(Frames s, int id) {
        for (int i = s.depth - 1; i >= 0; i--) if (s.base[i] == id) return i;
        return -1;
    }

    // ---------- fields ----------
    public static void read(int writer, int reader) {
        if (on) DATA.add(((long) writer << 32) | reader);
    }

    static final ThreadLocal<int[]> VIA = new ThreadLocal<int[]>() {
        @Override
        protected int[] initialValue() {
            return new int[1];
        }
    };

    /** The next access goes through a method that the compiler made for nested classes. */
    public static void via(int key) {
        VIA.get()[0] = key;
    }

    /** Place of the code that called the made method: the pairs name it by its method and line, and the field by the made method. */
    public static int viaSite(int field) {
        return Via.site(VIA.get()[0], field);
    }

    static final class Via {
        static final java.util.HashMap<Long, Integer> IDS = new java.util.HashMap<>();
        static final ArrayList<long[]> ALL = new ArrayList<>();
        static final int FIRST = 1 << 28;

        static synchronized int site(int key, int field) {
            long k = ((long) key << 32) | field;
            Integer id = IDS.get(k);
            if (id == null) {
                IDS.put(k, id = FIRST + ALL.size());
                ALL.add(new long[] {key, field});
            }
            return id;
        }
    }

    // ---------- objects whose content is followed ----------
    static final class Entry extends WeakReference<Object> {
        final int hash;
        Object data;
        Entry next;

        Entry(Object o, int hash, Object data, Entry next, ReferenceQueue<Object> q) {
            super(o, q);
            this.hash = hash;
            this.data = data;
            this.next = next;
        }
    }

    static final class Shadows {
        Entry[] table = new Entry[1 << 12];
        int size;
        final ReferenceQueue<Object> queue = new ReferenceQueue<>();

        synchronized Object get(Object o) {
            int h = System.identityHashCode(o);
            for (Entry e = table[h & table.length - 1]; e != null; e = e.next) if (e.hash == h && e.get() == o) return e.data;
            return null;
        }

        synchronized void put(Object o, Object data) {
            int h = System.identityHashCode(o);
            for (Entry e = table[h & table.length - 1]; e != null; e = e.next)
                if (e.hash == h && e.get() == o) {
                    e.data = data;
                    return;
                }
            for (Object x; (x = queue.poll()) != null; ) remove((Entry) x);
            if (++size > table.length) {
                Entry[] old = table;
                table = new Entry[old.length * 2];
                for (Entry e : old)
                    while (e != null) {
                        Entry n = e.next;
                        e.next = table[e.hash & table.length - 1];
                        table[e.hash & table.length - 1] = e;
                        e = n;
                    }
            }
            int i = h & table.length - 1;
            table[i] = new Entry(o, h, data, table[i], queue);
        }

        private void remove(Entry gone) {
            int i = gone.hash & table.length - 1;
            for (Entry e = table[i], p = null; e != null; p = e, e = e.next)
                if (e == gone) {
                    if (p == null) table[i] = e.next;
                    else p.next = e.next;
                    size--;
                    return;
                }
        }
    }

    static final Shadows ARRAYS = new Shadows(), HELD = new Shadows(), TEXTS = new Shadows();
    static final int LARGE = 1 << 20;

    static final class Last {
        Object array;
        int[] writers;
    }

    static final ThreadLocal<Last> LAST = new ThreadLocal<Last>() {
        @Override
        protected Last initialValue() {
            return new Last();
        }
    };

    static int[] writers(Object array, boolean make) {
        Last l = LAST.get();
        if (l.array == array) return l.writers;
        int[] w = (int[]) ARRAYS.get(array);
        if (w == null && make) {
            int n = java.lang.reflect.Array.getLength(array);
            if (n > LARGE) return null;
            ARRAYS.put(array, w = new int[n]);
        }
        if (w != null) {
            l.array = array;
            l.writers = w;
        }
        return w;
    }

    public static void astore(Object array, int i, int site) {
        if (!on || array == null) return;
        int[] w = writers(array, true);
        if (w != null && i >= 0 && i < w.length) w[i] = site;
    }

    public static void aload(Object array, int i, int site) {
        if (!on || array == null) return;
        int[] w = writers(array, false);
        DATA.add(((long) (w != null && i >= 0 && i < w.length ? w[i] : 0) << 32) | site);
    }

    public static void arraycopy(Object from, int a, Object to, int b, int n, int site) {
        System.arraycopy(from, a, to, b, n);
        if (on && n > 0) copied(from, a, to, b, n, site);
    }

    static void copied(Object from, int a, Object to, int b, int n, int site) {
        int[] r = writers(from, false), w = writers(to, true);
        if (r != null) for (int i = a, last = 0; i < a + n && i < r.length; i++) if (r[i] != last && (last = r[i]) != 0) DATA.add(((long) last << 32) | site);
        if (w != null) Arrays.fill(w, b, Math.min(b + n, w.length), site);
    }

    /** to = from.clone() or Arrays.copyOf(from, ...) */
    public static void cloned(Object from, Object to, int site) {
        if (on && from != null && to != null && to.getClass().isArray())
            copied(from, 0, to, 0, Math.min(java.lang.reflect.Array.getLength(from), java.lang.reflect.Array.getLength(to)), site);
    }

    public static void filled(Object array, int site) {
        if (!on || array == null) return;
        int[] w = writers(array, true);
        if (w != null) Arrays.fill(w, site);
    }

    // ---------- library collections ----------
    static boolean library(Object o) {
        return o != null && o.getClass().getClassLoader() == null;
    }

    static final int MANY = -1;

    @SuppressWarnings("unchecked")
    static IdentityHashMap<Object, Integer> held(Object c, boolean make) {
        IdentityHashMap<Object, Integer> h = (IdentityHashMap<Object, Integer>) HELD.get(c);
        if (h == null && make) HELD.put(c, h = new IdentityHashMap<>());
        return h;
    }

    /** x was put into c. An object that two places put into one collection is not judged. */
    public static void put(Object c, Object x, int site) {
        if (!on || x == null || !library(c)) return;
        IdentityHashMap<Object, Integer> h = held(c, true);
        synchronized (h) {
            Integer old = h.put(x, site);
            if (old != null && old != site) h.put(x, MANY);
        }
    }

    public static void putAll(Object c, Object from, int site) {
        if (!on || !library(c)) return;
        if (from instanceof Map) {
            if (!library(from)) return;
            for (Map.Entry<?, ?> e : ((Map<?, ?>) from).entrySet()) {
                got(from, e.getKey(), site);
                got(from, e.getValue(), site);
                put(c, e.getKey(), site);
                put(c, e.getValue(), site);
            }
        } else if (from instanceof Collection && library(from)) {
            for (Object x : (Collection<?>) from) {
                got(from, x, site);
                put(c, x, site);
            }
        }
    }

    /** x was taken out of c. */
    public static void got(Object c, Object x, int site) {
        if (!on || x == null || !library(c)) return;
        IdentityHashMap<Object, Integer> h = held(c, false);
        Integer w = null;
        if (h != null) synchronized (h) {
            w = h.get(x);
        }
        if (w == null && x instanceof Map.Entry) {
            if (h != null) HELD.put(x, h);
            return;
        }
        DATA.add(((long) (w == null ? 0 : w == MANY ? 1 : w) << 32) | site);
    }

    /** Several forms of the call: the object is on the stack below, the result above. */
    public static Object gotFrom(Object c, Object x, int site) {
        got(c, x, site);
        return x;
    }

    /** view is another look at the content of c: an iterator, keySet(), subList(), unmodifiableList(). */
    public static void view(Object c, Object view) {
        if (!on || view == null || !library(c) || !library(view) || view == c) return;
        IdentityHashMap<Object, Integer> h = held(c, true);
        if (HELD.get(view) != h) HELD.put(view, h);
    }

    static final ThreadLocal<ArrayList<Object>> SOURCE = new ThreadLocal<ArrayList<Object>>() {
        @Override
        protected ArrayList<Object> initialValue() {
            return new ArrayList<>();
        }
    };

    /** The argument of new ArrayList(x), kept until the constructor returns. */
    public static void source(Object x) {
        ArrayList<Object> s = SOURCE.get();
        if (s.size() > 64) s.clear();
        s.add(x);
    }

    public static void made(Object c, int site) {
        ArrayList<Object> s = SOURCE.get();
        if (!s.isEmpty()) putAll(c, s.remove(s.size() - 1), site);
    }

    public static void toArray(Object c, Object array, int site) {
        if (!on || array == null || !library(c) || !(c instanceof Collection)) return;
        for (Object x : (Collection<?>) c) got(c, x, site);
        filled(array, site);
    }

    // ---------- text ----------
    public static void appended(Object b, int site) {
        if (!on || b == null) return;
        int[] w = (int[]) TEXTS.get(b);
        int n = w == null ? 0 : w[0];
        for (int i = 1; i <= n; i++) if (w[i] == site) return;
        if (w == null || n + 1 == w.length) {
            w = w == null ? new int[4] : Arrays.copyOf(w, w.length * 2);
            TEXTS.put(b, w);
        }
        w[++w[0]] = site;
    }

    /** A part of the text was removed or replaced: which one stays is not known. */
    public static void cut(Object b) {
        if (!on || b == null) return;
        int[] w = (int[]) TEXTS.get(b);
        if (w != null) w[0] = 0;
    }

    public static void built(Object b, int site) {
        if (!on || b == null) return;
        int[] w = (int[]) TEXTS.get(b);
        if (w != null) for (int i = 1; i <= w[0]; i++) DATA.add(((long) w[i] << 32) | site);
    }

    // ---------- the end ----------
    public static void dump(PrintWriter out) {
        on = false;
        for (long k : CALLS.table) if (k != 0) out.println("C\t" + (k >>> 32) + "\t" + (k & 0xffffffffL));
        for (long k : DATA.table) if (k != 0) out.println("D\t" + (k >>> 32) + "\t" + (k & 0xffffffffL));
        synchronized (Via.class) {
            for (int i = 0; i < Via.ALL.size(); i++) out.println("V\t" + (Via.FIRST + i) + "\t" + Via.ALL.get(i)[0] + "\t" + Via.ALL.get(i)[1]);
        }
    }
}
