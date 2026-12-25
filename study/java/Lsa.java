import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.Pattern;
import java.util.stream.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.*;

/**
 * Log automata built from byte code: the "full" one lets every action throw, the "plain" one
 * only explicit throws and calls to methods that declare exceptions.
 *
 * usage: Lsa <class dirs, comma> <classpath> <traces.tsv> <out.tsv> <stats.txt> <callbacks true|false>
 */
public class Lsa {
    static final int UP = 0, DOWN = 1, TOP = 2;
    static final long SRC = -2, END = -1;
    static final Set<String> LEVELS = Set.of("trace", "debug", "info", "warn", "error");

    static final class M {
        int id; ClassNode owner; MethodNode node; AbstractInsnNode[] in;
        int[][] handlers; boolean[] catchAll; int[] line;
        boolean[] x = new boolean[2], ax = new boolean[2];
        BitSet[] y = {new BitSet(), new BitSet()}, ay = {new BitSet(), new BitSet()};
        String[][] handlerTypes;
        Map<Integer, Call> calls = new HashMap<>();
        Map<Integer, Site> sites = new HashMap<>();
        String shortName() { return owner.name + "." + node.name; }
    }
    static final class Call { List<M> targets = new ArrayList<>(); boolean external, repeat; List<String> declares = List.of(); }
    static final class Site {
        int id; M m; int i; String level; Pattern template;
        String key() { return m.owner.name + ":" + m.line[i] + ":" + level; }
    }
    static final class Move {
        final int kind, target; final M g; final int cross;   // kind 0 local, 1 exit, 2 throw out, 3 enter g
        Move(int kind, int target, M g, int cross) { this.kind = kind; this.target = target; this.g = g; this.cross = cross; }
    }

    static final Map<String, ClassNode> app = new HashMap<>();
    static final Map<String, M> methods = new LinkedHashMap<>();
    static final List<M> all = new ArrayList<>();
    static final List<Site> sites = new ArrayList<>();
    static final Map<String, List<Site>> byKey = new HashMap<>();
    static final Map<String, List<String>> subtypes = new HashMap<>();
    static final Map<String, List<M>> lambdas = new HashMap<>();
    static URLClassLoader lib;
    static boolean callbacks, typed, strict;
    static final List<String> types = new ArrayList<>(Collections.singletonList((String) null));   // 0 = any
    static final Map<String, Boolean> subtype = new HashMap<>();

    static String key(String c, String n, String d) { return c + "|" + n + "|" + d; }

    // ---- loading ----
    static void load(String dirs) throws IOException {
        for (String dir : dirs.split(",")) {
            try (Stream<Path> files = Files.walk(Paths.get(dir))) {
                for (Path p : files.filter(f -> f.toString().endsWith(".class")).sorted().collect(Collectors.toList())) {
                    ClassNode c = new ClassNode();
                    new ClassReader(Files.readAllBytes(p)).accept(c, 0);
                    app.put(c.name, c);
                }
            }
        }
        for (ClassNode c : app.values()) {
            for (String s : supers(c.name, new LinkedHashSet<>())) subtypes.computeIfAbsent(s, k -> new ArrayList<>()).add(c.name);
            for (MethodNode mn : c.methods) {
                if (mn.instructions.size() == 0) continue;
                M m = new M();
                m.id = all.size(); m.owner = c; m.node = mn; m.in = mn.instructions.toArray();
                methods.put(key(c.name, mn.name, mn.desc), m);
                all.add(m);
            }
        }
        for (M m : all) prepare(m);
        for (M m : all) calls(m);
    }

    static Set<String> supers(String name, Set<String> into) {
        if (name == null || !into.add(name)) return into;
        ClassNode c = app.get(name);
        if (c != null) {
            supers(c.superName, into);
            for (String i : c.interfaces) supers(i, into);
        }
        return into;
    }

    static void prepare(M m) {
        int n = m.in.length;
        m.handlers = new int[n][]; m.handlerTypes = new String[n][]; m.catchAll = new boolean[n]; m.line = new int[n];
        int line = 0;
        for (int i = 0; i < n; i++) {
            if (m.in[i] instanceof LineNumberNode) line = ((LineNumberNode) m.in[i]).line;
            m.line[i] = line;
        }
        InsnList il = m.node.instructions;
        for (int i = 0; i < n; i++) {
            List<Integer> h = new ArrayList<>();
            List<String> ht = new ArrayList<>();
            for (TryCatchBlockNode t : m.node.tryCatchBlocks) {
                if (il.indexOf(t.start) <= i && i < il.indexOf(t.end)) {
                    h.add(il.indexOf(t.handler));
                    ht.add(t.type);
                    if (t.type == null || t.type.equals("java/lang/Throwable")) { m.catchAll[i] = true; break; }
                }
            }
            m.handlers[i] = h.stream().mapToInt(Integer::intValue).toArray();
            m.handlerTypes[i] = ht.toArray(new String[0]);
        }
        Frame<SourceValue>[] frames = null;
        for (int i = 0; i < n; i++) {
            if (!(m.in[i] instanceof MethodInsnNode)) continue;
            MethodInsnNode c = (MethodInsnNode) m.in[i];
            if (!c.owner.equals("org/slf4j/Logger") || !LEVELS.contains(c.name)) continue;
            Site s = new Site();
            s.id = sites.size(); s.m = m; s.i = i; s.level = c.name.toUpperCase();
            try {
                if (frames == null) frames = new Analyzer<>(new SourceInterpreter()).analyze(m.owner.name, m.node);
                Type[] args = Type.getArgumentTypes(c.desc);
                for (int a = 0; a < args.length; a++) {
                    if (!args[a].getDescriptor().equals("Ljava/lang/String;")) continue;
                    SourceValue v = frames[i].getStack(frames[i].getStackSize() - args.length + a);
                    if (v.insns.size() == 1) {
                        AbstractInsnNode src = v.insns.iterator().next();
                        String t = null;
                        if (src instanceof LdcInsnNode && ((LdcInsnNode) src).cst instanceof String)
                            t = (String) ((LdcInsnNode) src).cst;
                        else if (src instanceof InvokeDynamicInsnNode
                                && ((InvokeDynamicInsnNode) src).name.equals("makeConcatWithConstants"))
                            t = ((String) ((InvokeDynamicInsnNode) src).bsmArgs[0]).replace("\u0001", "{}").replace("\u0002", "{}");
                        // a template without a single constant character would match anything: leave it unresolved
                        if (t != null && !t.replace("{}", "").isBlank())
                            s.template = Pattern.compile(Arrays.stream(t.split("\\{\\}", -1)).map(Pattern::quote)
                                    .collect(Collectors.joining(".*?")), Pattern.DOTALL);
                    }
                    break;
                }
            } catch (AnalyzerException e) {
                throw new IllegalStateException(e);
            }
            sites.add(s);
            m.sites.put(i, s);
            byKey.computeIfAbsent(s.key(), k -> new ArrayList<>()).add(s);
        }
    }

    static M resolve(String owner, String name, String desc) {
        for (String c = owner; c != null && app.containsKey(c); c = app.get(c).superName) {
            M m = methods.get(key(c, name, desc));
            if (m != null) return m;
        }
        for (String s : supers(owner, new LinkedHashSet<>())) {
            M m = methods.get(key(s, name, desc));
            if (m != null) return m;
        }
        return null;
    }

    static final Map<String, List<String>> declared = new HashMap<>();

    static List<String> declaredExceptions(String owner, String name, String desc) {
        String k = key(owner, name, desc);
        List<String> cached = declared.get(k);
        if (cached != null) return cached;
        List<String> result = List.of();
        Deque<String> todo = new ArrayDeque<>();
        todo.add(owner.startsWith("[") ? "java/lang/Object" : owner);
        Set<String> seen = new HashSet<>();
        while (!todo.isEmpty()) {
            String c = todo.poll();
            if (!seen.add(c)) continue;
            ClassNode node = app.get(c);
            if (node == null) {
                try (InputStream is = lib.getResourceAsStream(c + ".class")) {
                    if (is == null) continue;
                    node = new ClassNode();
                    new ClassReader(is).accept(node, ClassReader.SKIP_CODE);
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            }
            MethodNode found = node.methods.stream().filter(x -> x.name.equals(name) && x.desc.equals(desc)).findFirst().orElse(null);
            if (found != null) { if (found.exceptions != null) result = found.exceptions; break; }
            if (node.superName != null) todo.add(node.superName);
            todo.addAll(node.interfaces);
        }
        declared.put(k, result);
        return result;
    }

    static void calls(M m) {
        for (int i = 0; i < m.in.length; i++) {
            if (m.in[i] instanceof InvokeDynamicInsnNode && callbacks) {
                InvokeDynamicInsnNode d = (InvokeDynamicInsnNode) m.in[i];
                if (!d.bsm.getOwner().equals("java/lang/invoke/LambdaMetafactory")) continue;
                Handle h = (Handle) d.bsmArgs[1];
                M target = methods.get(key(h.getOwner(), h.getName(), h.getDesc()));
                if (target == null) continue;
                Call c = new Call();
                c.targets.add(target); c.external = true; c.repeat = true;
                m.calls.put(i, c);
                String iface = Type.getReturnType(d.desc).getInternalName();
                lambdas.computeIfAbsent(iface + "." + d.name, k -> new ArrayList<>()).add(target);
            }
        }
        for (int i = 0; i < m.in.length; i++) {
            if (!(m.in[i] instanceof MethodInsnNode) || m.sites.containsKey(i)) continue;
            MethodInsnNode n = (MethodInsnNode) m.in[i];
            Call c = new Call();
            Set<M> targets = new LinkedHashSet<>();
            boolean virtual = n.getOpcode() == Opcodes.INVOKEVIRTUAL || n.getOpcode() == Opcodes.INVOKEINTERFACE;
            if (!virtual) {
                M t = resolve(n.owner, n.name, n.desc);
                if (t != null) targets.add(t);
            } else if (app.containsKey(n.owner) || !Set.of("toString", "hashCode", "equals", "<init>").contains(n.name)) {
                if (app.containsKey(n.owner)) {
                    M t = resolve(n.owner, n.name, n.desc);
                    if (t != null) targets.add(t);
                }
                for (String sub : subtypes.getOrDefault(n.owner, List.of())) {
                    if ((app.get(sub).access & (Opcodes.ACC_INTERFACE | Opcodes.ACC_ABSTRACT)) != 0) continue;
                    M t = resolve(sub, n.name, n.desc);
                    if (t != null) targets.add(t);
                }
            }
            c.targets.addAll(targets);
            c.external = targets.isEmpty() || (!app.containsKey(n.owner) && virtual);
            if (c.external) c.declares = declaredExceptions(n.owner, n.name, n.desc);
            m.calls.put(i, c);
        }
        for (Map.Entry<Integer, Call> e : m.calls.entrySet()) {
            if (e.getValue().repeat || !(m.in[e.getKey()] instanceof MethodInsnNode)) continue;
            MethodInsnNode n = (MethodInsnNode) m.in[e.getKey()];
            for (M t : lambdas.getOrDefault(n.owner + "." + n.name, List.of()))
                if (!e.getValue().targets.contains(t)) e.getValue().targets.add(t);
        }
    }

    // ---- one action ----
    static boolean mayThrow(AbstractInsnNode a) {
        int o = a.getOpcode();
        if (a instanceof MethodInsnNode || a instanceof InvokeDynamicInsnNode || a instanceof FieldInsnNode) return true;
        if (o >= Opcodes.IALOAD && o <= Opcodes.SALOAD) return true;
        if (o >= Opcodes.IASTORE && o <= Opcodes.SASTORE) return true;
        return o == Opcodes.IDIV || o == Opcodes.IREM || o == Opcodes.LDIV || o == Opcodes.LREM
                || o == Opcodes.ARRAYLENGTH || o == Opcodes.CHECKCAST || o == Opcodes.NEW || o == Opcodes.NEWARRAY
                || o == Opcodes.ANEWARRAY || o == Opcodes.MULTIANEWARRAY || o == Opcodes.MONITORENTER;
    }

    static ClassNode anyClass(String name) {
        ClassNode node = app.get(name);
        if (node != null) return node;
        try (InputStream is = lib.getResourceAsStream(name + ".class")) {
            if (is == null) return null;
            node = new ClassNode();
            new ClassReader(is).accept(node, ClassReader.SKIP_CODE);
            return node;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static boolean isSubtype(String type, String of) {
        Boolean cached = subtype.get(type + " " + of);
        if (cached != null) return cached;
        boolean result = false;
        for (String c = type; c != null && !result; ) {
            result = c.equals(of);
            ClassNode node = result ? null : anyClass(c);
            c = node == null ? null : node.superName;
        }
        subtype.put(type + " " + of, result);
        return result;
    }

    static int typeId(String name) {
        int id = types.indexOf(name);
        if (id < 0) { id = types.size(); types.add(name); }
        return id;
    }

    /** which handlers of instruction i an exception of type t reaches; true if it can also leave the method */
    static boolean dispatch(M m, int i, int t, List<Integer> reached) {
        String type = types.get(t);
        for (int k = 0; k < m.handlers[i].length; k++) {
            String h = m.handlerTypes[i][k];
            if (h == null || h.equals("java/lang/Throwable") || type != null && isSubtype(type, h)) {
                reached.add(m.handlers[i][k]);
                return false;
            }
            if (type == null || isSubtype(h, type)) reached.add(m.handlers[i][k]);
        }
        return true;
    }

    static void excMoves(M m, int i, int t, int cross, M g, List<Move> out) {
        List<Integer> reached = new ArrayList<>();
        boolean leaves = dispatch(m, i, t, reached);
        for (int h : reached) out.add(new Move(0, h, g, cross));
        if (leaves) out.add(new Move(2 + t, -1, g, cross));
    }

    /** the class of the thrown object, known only for "throw new T(...)" */
    static int thrown(M m, int i, int full) {
        if (!typed || full == 1) return 0;
        int k = i - 1;
        while (k >= 0 && m.in[k].getOpcode() < 0) k--;
        if (k >= 0 && m.in[k] instanceof MethodInsnNode && ((MethodInsnNode) m.in[k]).name.equals("<init>"))
            return typeId(((MethodInsnNode) m.in[k]).owner);
        return 0;
    }

    static List<Move> moves(M m, int i, int full) { return moves(m, i, full, false); }

    /** any=true ignores logger calls inside callees: it asks only whether they can return at all */
    static List<Move> moves(M m, int i, int full, boolean any) {
        List<Move> out = new ArrayList<>();
        AbstractInsnNode a = m.in[i];
        int o = a.getOpcode();
        InsnList il = m.node.instructions;
        Call c = m.calls.get(i);
        if (o >= Opcodes.IRETURN && o <= Opcodes.RETURN) out.add(new Move(1, -1, null, 0));
        else if (o == Opcodes.ATHROW) excMoves(m, i, thrown(m, i, full), 0, null, out);
        else if (c != null) {
            for (M g : c.targets) {
                out.add(new Move(-1, 0, g, 0));
                if (any ? g.ax[full] : g.x[full]) {
                    if (c.repeat) out.add(new Move(0, i, g, 1));
                    out.add(new Move(0, i + 1, g, 1));
                }
                BitSet raised = any ? g.ay[full] : g.y[full];
                for (int t = raised.nextSetBit(0); t >= 0; t = raised.nextSetBit(t + 1)) excMoves(m, i, t, 2 + t, g, out);
            }
            if (c.external || c.targets.isEmpty()) out.add(new Move(0, i + 1, null, 0));
            if (full == 1 || !typed && !c.declares.isEmpty()) excMoves(m, i, 0, 0, null, out);
            else if (typed) for (String d : c.declares) excMoves(m, i, typeId(d), 0, null, out);
        } else {
            if (a instanceof JumpInsnNode) {
                out.add(new Move(0, il.indexOf(((JumpInsnNode) a).label), null, 0));
                if (o != Opcodes.GOTO) out.add(new Move(0, i + 1, null, 0));
            } else if (a instanceof TableSwitchInsnNode) {
                TableSwitchInsnNode s = (TableSwitchInsnNode) a;
                Set<LabelNode> ls = new LinkedHashSet<>(s.labels); ls.add(s.dflt);
                for (LabelNode l : ls) out.add(new Move(0, il.indexOf(l), null, 0));
            } else if (a instanceof LookupSwitchInsnNode) {
                LookupSwitchInsnNode s = (LookupSwitchInsnNode) a;
                Set<LabelNode> ls = new LinkedHashSet<>(s.labels); ls.add(s.dflt);
                for (LabelNode l : ls) out.add(new Move(0, il.indexOf(l), null, 0));
            } else if (i + 1 < m.in.length) out.add(new Move(0, i + 1, null, 0));
            if (full == 1 && mayThrow(a) && !m.sites.containsKey(i)) excMoves(m, i, 0, 0, null, out);
        }
        return out;
    }

    static void summaries() {
        for (int full = 0; full < 2; full++) {
            for (boolean any : new boolean[]{true, false}) {
                boolean changed = true;
                while (changed) {
                    changed = false;
                    for (M m : all) {
                        BitSet seen = new BitSet();
                        Deque<Integer> todo = new ArrayDeque<>(List.of(0));
                        seen.set(0);
                        boolean[] x = any ? m.ax : m.x;
                        BitSet y = any ? m.ay[full] : m.y[full];
                        while (!todo.isEmpty()) {
                            int i = todo.poll();
                            if (!any && m.sites.containsKey(i)) continue;
                            for (Move v : moves(m, i, full, any)) {
                                if (v.kind == 1 && !x[full]) { x[full] = true; changed = true; }
                                if (v.kind >= 2 && !y.get(v.kind - 2)) { y.set(v.kind - 2); changed = true; }
                                if (v.kind == 0 && !seen.get(v.target)) { seen.set(v.target); todo.add(v.target); }
                            }
                        }
                    }
                }
            }
        }
    }

    // ---- traversal between logger calls ----
    static final class Edge {
        final long from; final M g; final int cross; final List<M> via;
        Edge(long from, M g, int cross, List<M> via) { this.from = from; this.g = g; this.cross = cross; this.via = via; }
    }
    static final class Trav {
        final Set<Site> next = new LinkedHashSet<>(); boolean end;
        final Map<Long, List<Edge>> preds = new HashMap<>();
        final Deque<Long> todo = new ArrayDeque<>();
        void add(long node, Edge e) {
            List<Edge> l = preds.get(node);
            if (l == null) {
                preds.put(node, l = new ArrayList<>());
                if (node != END) todo.add(node);
            }
            l.add(e);
        }
    }
    static long node(M m, int i, int mode) { return ((long) m.id << 32) | ((long) i << 2) | mode; }
    static M nodeMethod(long n) { return all.get((int) (n >>> 32)); }
    static int nodeInsn(long n) { return (int) (n & 0xffffffffL) >>> 2; }

    static final class Entry {
        final M e0; final int full;
        Map<M, List<long[]>> callers = new HashMap<>();
        final Set<M> reachable = new LinkedHashSet<>();
        final Map<Integer, Trav> cache = new HashMap<>();
        Entry(M e0, int full) {
            this.e0 = e0; this.full = full;
            Deque<M> todo = new ArrayDeque<>(List.of(e0));
            reachable.add(e0);
            while (!todo.isEmpty()) {
                M m = todo.poll();
                BitSet seen = new BitSet();
                Deque<Integer> q = new ArrayDeque<>(List.of(0));
                seen.set(0);
                while (!q.isEmpty()) {
                    int i = q.poll();
                    for (Move v : moves(m, i, full, true)) {
                        if (v.kind == 0 && !seen.get(v.target)) { seen.set(v.target); q.add(v.target); }
                        if (v.kind == -1) {
                            callers.computeIfAbsent(v.g, k -> new ArrayList<>()).add(new long[]{m.id, i});
                            if (reachable.add(v.g)) todo.add(v.g);
                        }
                    }
                }
            }
        }

        /** source null stands for the start of the request */
        Trav from(Site source) {
            int id = source == null ? -1 : source.id;
            Trav t = cache.get(id);
            if (t != null) return t;
            t = new Trav();
            if (source == null) t.add(node(e0, 0, TOP), new Edge(SRC, null, 0, List.of()));
            else for (Move v : moves(source.m, source.i, 0))
                if (v.kind == 0) t.add(node(source.m, v.target, UP), new Edge(SRC, null, 0, List.of()));
            while (!t.todo.isEmpty()) {
                long n = t.todo.poll();
                M m = nodeMethod(n);
                int i = nodeInsn(n), mode = (int) (n & 3);
                Site s = m.sites.get(i);
                if (s != null) { t.next.add(s); continue; }
                for (Move v : moves(m, i, full)) {
                    if (v.kind == -1) t.add(node(v.g, 0, DOWN), new Edge(n, null, 0, List.of()));
                    else if (v.kind == 0) t.add(node(m, v.target, mode), new Edge(n, v.g, v.cross, List.of()));
                    else leave(t, m, v.kind, mode, n, v.g, v.cross, List.of(m), new HashSet<>());
                }
            }
            cache.put(id, t);
            return t;
        }

        void leave(Trav t, M m, int kind, int mode, long from, M g, int cross, List<M> via, Set<String> done) {
            if (mode == DOWN) return;
            if (m == e0 && (kind == 1 || full == 1 || !strict)) { t.end = true; t.add(END, new Edge(from, g, cross, via)); }
            if (mode != UP) return;
            for (long[] c : callers.getOrDefault(m, List.of())) {
                M caller = all.get((int) c[0]);
                int i = (int) c[1];
                List<M> through = new ArrayList<>(via);
                through.add(caller);
                if (kind == 1) {
                    if (caller.calls.get(i).repeat) t.add(node(caller, i, UP), new Edge(from, g, cross, through));
                    t.add(node(caller, i + 1, UP), new Edge(from, g, cross, through));
                } else {
                    List<Integer> reached = new ArrayList<>();
                    boolean leaves = dispatch(caller, i, kind - 2, reached);
                    for (int h : reached) t.add(node(caller, h, UP), new Edge(from, g, cross, through));
                    if (leaves && done.add(caller.id + "")) leave(t, caller, kind, UP, from, g, cross, through, done);
                }
            }
        }
    }

    static final Map<String, Entry> entries = new HashMap<>();
    static Entry entry(M e0, int full) { return entries.computeIfAbsent(e0.id + ":" + full, k -> new Entry(e0, full)); }

    // ---- region of code between two logger calls ----
    static final class Region {
        final Set<String> methods = new TreeSet<>(), lines = new HashSet<>();
        final Set<String> crossed = new HashSet<>();
        void add(M m, int i) { methods.add(m.shortName()); if (m.line[i] > 0) lines.add(m.owner.name + ":" + m.line[i]); }
    }

    static void crossing(Region r, M g, int cross, int full) {
        if (g == null || cross == 0 || !r.crossed.add(g.id + ":" + cross)) return;
        Map<Integer, List<int[]>> preds = new HashMap<>();
        List<int[]> exits = new ArrayList<>();
        BitSet seen = new BitSet();
        Deque<Integer> todo = new ArrayDeque<>(List.of(0));
        seen.set(0);
        Map<String, M> gs = new HashMap<>();
        while (!todo.isEmpty()) {
            int i = todo.poll();
            if (g.sites.containsKey(i)) continue;
            for (Move v : moves(g, i, full)) {
                int gid = v.g == null ? -1 : v.g.id;
                if (v.kind == cross) exits.add(new int[]{i, gid, v.cross});
                if (v.kind == 0) {
                    preds.computeIfAbsent(v.target, k -> new ArrayList<>()).add(new int[]{i, gid, v.cross});
                    if (!seen.get(v.target)) { seen.set(v.target); todo.add(v.target); }
                }
            }
        }
        BitSet back = new BitSet();
        Deque<int[]> up = new ArrayDeque<>(exits);
        r.methods.add(g.shortName());
        while (!up.isEmpty()) {
            int[] e = up.poll();
            if (e[1] >= 0) crossing(r, all.get(e[1]), e[2], full);
            if (back.get(e[0])) continue;
            back.set(e[0]);
            r.add(g, e[0]);
            up.addAll(preds.getOrDefault(e[0], List.of()));
        }
    }

    static void region(Region r, Entry en, Site p, Set<Site> qs, boolean toEnd) {
        Trav t = en.from(p);
        Deque<Long> up = new ArrayDeque<>();
        for (long n : t.preds.keySet()) {
            if (n == END) { if (toEnd) up.add(n); continue; }
            Site s = nodeMethod(n).sites.get(nodeInsn(n));
            if (s != null && qs.contains(s)) up.add(n);
        }
        Set<Long> seen = new HashSet<>(up);
        while (!up.isEmpty()) {
            long n = up.poll();
            if (n != END) r.add(nodeMethod(n), nodeInsn(n));
            for (Edge e : t.preds.get(n)) {
                for (M m : e.via) r.methods.add(m.shortName());
                crossing(r, e.g, e.cross, en.full);
                if (e.from != SRC && seen.add(e.from)) up.add(e.from);
            }
        }
        if (p != null) r.add(p.m, p.i);
    }

    // ---- number of silent paths, capped at 2 ----
    static final Map<String, Integer> silent = new HashMap<>();

    static int silentCount(M g, int cross, int full) {
        String k = g.id + ":" + cross + ":" + full;
        Integer c = silent.get(k);
        if (c != null) return c;
        silent.put(k, 2); // recursion means unboundedly many
        Map<Integer, List<int[]>> preds = new HashMap<>();
        List<int[]> exits = new ArrayList<>();
        Deque<Integer> todo = new ArrayDeque<>(List.of(0));
        Set<Integer> seen = new HashSet<>(List.of(0));
        while (!todo.isEmpty()) {
            int i = todo.poll();
            if (g.sites.containsKey(i)) continue;
            for (Move v : moves(g, i, full)) {
                int gid = v.g == null ? -1 : v.g.id;
                if (v.kind == cross) exits.add(new int[]{i, gid, v.cross});
                if (v.kind == 0) {
                    preds.computeIfAbsent(v.target, x -> new ArrayList<>()).add(new int[]{i, gid, v.cross});
                    if (seen.add(v.target)) todo.add(v.target);
                }
            }
        }
        Map<Integer, Integer> memo = new HashMap<>();
        int total = 0;
        for (int[] e : exits) total = Math.min(2, total + paths(e[0], preds, memo, full) * weight(e[1], e[2], full));
        silent.put(k, total);
        return total;
    }

    static int weight(int g, int cross, int full) { return g < 0 || cross == 0 ? 1 : silentCount(all.get(g), cross, full); }

    static int paths(int i, Map<Integer, List<int[]>> preds, Map<Integer, Integer> memo, int full) {
        Integer c = memo.get(i);
        if (c != null) return c;
        memo.put(i, 2); // a cycle
        int total = i == 0 ? 1 : 0;
        for (int[] e : preds.getOrDefault(i, List.of()))
            total = Math.min(2, total + paths(e[0], preds, memo, full) * weight(e[1], e[2], full));
        memo.put(i, total);
        return total;
    }

    static int h(Trav t, long n, Map<Long, Integer> memo, int full) {
        if (n == SRC) return 1;
        Integer c = memo.get(n);
        if (c != null) return c;
        memo.put(n, 2);
        int total = 0;
        for (Edge e : t.preds.get(n))
            total = Math.min(2, total + h(t, e.from, memo, full) * weight(e.g == null ? -1 : e.g.id, e.cross, full));
        memo.put(n, total);
        return total;
    }

    static final Map<String, Integer> pairPaths = new HashMap<>();

    static void countPairs(Entry en, Site p) {
        Trav t = en.from(p);
        Map<Long, Integer> memo = new HashMap<>();
        Map<String, Integer> here = new HashMap<>();
        for (long n : t.preds.keySet()) {
            String q;
            if (n == END) q = "-|";
            else {
                Site s = nodeMethod(n).sites.get(nodeInsn(n));
                if (s == null) continue;
                q = "" + s.id;
            }
            here.merge(q, h(t, n, memo, en.full), (a, b) -> Math.min(2, a + b));
        }
        here.forEach((q, v) -> pairPaths.merge((p == null ? "|-" : "" + p.id) + ">" + q, v, Math::max));
    }

    // ---- matching ----
    static final class Line { String level, cls, thread, msg; int line; }

    static Set<Site> candidates(Line l, boolean template) {
        if (!template) return new LinkedHashSet<>(byKey.getOrDefault(l.cls + ":" + l.line + ":" + l.level, List.of()));
        return sites.stream().filter(s -> s.level.equals(l.level) && (s.template == null || s.template.matcher(l.msg).matches()))
                .collect(Collectors.toCollection(LinkedHashSet::new));
    }

    /** returns H_0..H_k; rejected is the 1-based line, lines+1 for the end, or -1 */
    static List<Set<Site>> match(Entry en, List<Set<Site>> c, int[] rejected) {
        List<Set<Site>> hs = new ArrayList<>();
        Set<Site> h = new LinkedHashSet<>();
        h.add(null);
        hs.add(h);
        rejected[0] = -1;
        for (int i = 0; i < c.size(); i++) {
            Set<Site> next = new LinkedHashSet<>();
            for (Site p : h) for (Site s : c.get(i)) if (en.from(p).next.contains(s)) next.add(s);
            if (next.isEmpty()) { rejected[0] = i + 1; return hs; }
            h = next;
            hs.add(h);
        }
        boolean end = false;
        for (Site p : h) end |= en.from(p).end;
        if (!end) rejected[0] = c.size() + 1;
        return hs;
    }

    static M entryMethod(String owner, String name) {
        for (String c = owner; c != null && app.containsKey(c); c = app.get(c).superName)
            for (MethodNode m : app.get(c).methods)
                if (m.name.equals(name)) return methods.get(key(c, m.name, m.desc));
        return null;
    }

    static void run(String[] a) throws Exception {
        List<URL> urls = new ArrayList<>();
        for (String p : a[1].split(File.pathSeparator)) if (!p.isEmpty()) urls.add(new File(p).toURI().toURL());
        lib = new URLClassLoader(urls.toArray(new URL[0]), ClassLoader.getSystemClassLoader());
        callbacks = Boolean.parseBoolean(a[5]);
        typed = a.length > 6 && Boolean.parseBoolean(a[6]);
        strict = a.length > 7 && Boolean.parseBoolean(a[7]);
        long start = System.currentTimeMillis();
        load(a[0]);
        summaries();
        Map<String, String> cache = new HashMap<>();
        Set<String> paired = new HashSet<>();
        int noEntry = 0;
        try (BufferedReader in = Files.newBufferedReader(Paths.get(a[2])); PrintWriter out = new PrintWriter(a[3])) {
            for (String row; (row = in.readLine()) != null; ) {
                String[] f = row.split("\t", -1);
                // id, entry class.method, kind, true method, events
                String id = f[0], kind = f[2], truth = f[3];
                if (kind.equals("train")) continue;
                String[] e = f[1].split("#");
                M e0 = entryMethod(e[0], e[1]);
                if (e0 == null) { noEntry++; continue; }
                String k = f[1] + "\t" + truth + "\t" + f[4];
                String result = cache.get(k);
                if (result == null) {
                    List<Line> lines = new ArrayList<>();
                    int foreign = 0;
                    for (String ev : f[4].isEmpty() ? new String[0] : f[4].split("\u0002")) {
                        String[] p = ev.split("\u0003", -1);
                        Line l = new Line();
                        l.level = p[0]; l.cls = p[1].replace('.', '/'); l.line = Integer.parseInt(p[2]); l.thread = p[3]; l.msg = p[4];
                        if (app.containsKey(l.cls)) lines.add(l); else foreign++;
                    }
                    result = check(e0, lines, truth, kind.equals("healthy"), paired) + "\t" + foreign;
                    cache.put(k, result);
                }
                out.println(id + "\t" + kind + "\t" + result);
            }
        }
        long one = pairPaths.values().stream().filter(v -> v == 1).count();
        try (PrintWriter st = new PrintWriter(a[4])) {
            st.println("classes=" + app.size() + " methods=" + all.size() + " sites=" + sites.size()
                    + " unresolved_sites=" + sites.stream().filter(s -> s.template == null).count()
                    + " plain_pairs=" + pairPaths.size() + " plain_pairs_one_path=" + one
                    + " missing_entries=" + noEntry + " seconds=" + (System.currentTimeMillis() - start) / 1000);
        }
    }

    static String check(M e0, List<Line> lines, String truth, boolean healthy, Set<String> paired) {
        Entry full = entry(e0, 1), plain = entry(e0, 0);
        List<Set<Site>> known = lines.stream().map(l -> candidates(l, false)).collect(Collectors.toList());
        int[] fr = new int[1], pr = new int[1], tr = new int[1];
        match(full, known, fr);
        List<Set<Site>> ph = match(plain, known, pr);
        String why = "";
        if (fr[0] > 0) {
            int j = fr[0];
            why = (j >= 2 ? lines.get(j - 2).cls + ":" + lines.get(j - 2).line : "start") + " -> "
                    + (j <= lines.size() ? lines.get(j - 1).cls + ":" + lines.get(j - 1).line : "end");
        }
        int segMethods = 0, segLines = 0, hit = 0, hitEarlier = 0;
        if (fr[0] < 0 && pr[0] > 0) {
            int j = pr[0];
            Region r = new Region();
            boolean end = j > lines.size();
            for (Site p : ph.get(j - 1)) region(r, full, p, end ? Set.of() : known.get(j - 1), end);
            segMethods = r.methods.size();
            segLines = r.lines.size();
            hit = r.methods.contains(truth) ? 1 : 0;
            Region earlier = new Region();
            List<Set<Site>> fh = match(full, known, new int[1]);
            for (int i = 1; i <= j && hit == 0; i++) {
                boolean last = i > lines.size();
                for (Site p : fh.get(i - 1)) region(earlier, full, p, last ? Set.of() : known.get(i - 1), last);
            }
            hitEarlier = hit == 1 || earlier.methods.contains(truth) ? 1 : 0;
        }
        List<Set<Site>> byTemplate = lines.stream().map(l -> candidates(l, true)).collect(Collectors.toList());
        List<Set<Site>> th = match(full, byTemplate, tr);
        int unique = 0, matched = th.size() - 1, wrong = 0, unresolved = 0;
        for (int i = 1; i < th.size(); i++) if (th.get(i).size() == 1) unique++;
        for (int i = 0; i < lines.size(); i++) {
            Set<Site> t = byTemplate.get(i);
            if (!known.get(i).isEmpty() && known.get(i).stream().noneMatch(t::contains)) wrong++;
            if (known.get(i).stream().anyMatch(s -> s.template == null)) unresolved++;
        }
        if (healthy) {
            Set<Site> sources = new LinkedHashSet<>();
            sources.add(null);
            known.forEach(sources::addAll);
            for (Site p : sources) if (paired.add(e0.id + ":" + (p == null ? -1 : p.id))) countPairs(plain, p);
        }
        long threads = lines.stream().map(l -> l.thread).distinct().count();
        return String.join("\t", "" + lines.size(), "" + fr[0], "" + pr[0], "" + segMethods, "" + segLines, "" + hit,
                "" + hitEarlier, "" + plain.reachable.size(), "" + tr[0], "" + unique, "" + matched, "" + wrong,
                "" + unresolved, "" + threads, why);
    }

    public static void main(String[] args) throws Exception {
        Throwable[] failure = new Throwable[1];
        Thread t = new Thread(null, () -> {
            try { run(args); } catch (Throwable e) { failure[0] = e; }
        }, "lsa", 1L << 29);
        t.start();
        t.join();
        if (failure[0] != null) { failure[0].printStackTrace(); System.exit(1); }
    }
}
