import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.Type;
import jdk.internal.org.objectweb.asm.commons.SerialVersionUIDAdder;
import jdk.internal.org.objectweb.asm.tree.*;

/**
 * Instruments class files on disk. java Instrument data|calls OUT TABLE P:classes T:test-classes ...
 * calls: every method reports that it is entered and left. data: also who wrote what is read. The number of the last writer of a field is kept in a second field next to it, so an object needs no table.
 */
public final class Instrument implements Opcodes {
    static final String RT = "rt/Rt", SHADOW = "$rw$", OBJECT = "Ljava/lang/Object;";
    static final Map<String, Info> INDEX = new HashMap<>();
    static PrintWriter table;
    static int next = 2;                 // 0: nobody, 1: more than one place
    static boolean data;

    static final class Info {
        String parent;
        List<String> interfaces;
        boolean isInterface;
        final Map<String, Integer> fields = new HashMap<>();
        Path file;
        boolean test;
    }

    public static void main(String[] args) throws Exception {
        data = args[0].equals("data");
        Path out = Paths.get(args[1]);
        for (int i = 3; i < args.length; i++) index(Paths.get(args[i].substring(2)), args[i].startsWith("T:"));
        int[] levels = new int[4];
        try (PrintWriter w = new PrintWriter(args[2], "UTF-8")) {
            table = w;
            for (Map.Entry<String, Info> e : new java.util.TreeMap<>(INDEX).entrySet()) {
                byte[] bytes = Files.readAllBytes(e.getValue().file), result = null;
                int level = data ? 3 : 1;
                String why = "";
                for (; level >= 0 && result == null; level--) {
                    try {
                        result = transform(bytes, e.getValue(), level);
                    } catch (Throwable t) {                 // a method can become too long
                        why = t.toString().split("\n")[0];
                    }
                }
                levels[++level]++;
                if (result == null) throw new IllegalStateException(e.getKey() + " " + why);
                if (level < (data ? 3 : 1)) w.println("W\t" + e.getKey() + "\t" + level + "\t" + why);
                Path to = out.resolve(e.getKey() + ".class");
                Files.createDirectories(to.getParent());
                Files.write(to, result);
            }
        }
        System.out.println("classes by level " + java.util.Arrays.toString(levels) + ", places " + next);
    }

    static void index(Path dir, boolean test) throws IOException {
        List<Path> files;
        try (Stream<Path> s = Files.walk(dir)) {
            files = s.filter(p -> p.toString().endsWith(".class") && !p.toString().endsWith("module-info.class")).sorted().collect(Collectors.toList());
        }
        for (Path p : files) {
            ClassNode cn = new ClassNode();
            new ClassReader(Files.readAllBytes(p)).accept(cn, ClassReader.SKIP_CODE);
            if (INDEX.containsKey(cn.name)) continue;
            Info i = new Info();
            i.parent = cn.superName;
            i.interfaces = cn.interfaces;
            i.isInterface = (cn.access & ACC_INTERFACE) != 0;
            i.file = p;
            i.test = test;
            for (FieldNode f : cn.fields) i.fields.put(f.name + " " + f.desc, f.access);
            INDEX.put(cn.name, i);
        }
    }

    /** Class of the project that declares the field, null when a library declares it. */
    static String declares(String owner, String name, String desc) {
        Info i = INDEX.get(owner);
        if (i == null) return null;
        if (i.fields.containsKey(name + " " + desc)) return owner;
        for (String s : i.interfaces) {
            String d = declares(s, name, desc);
            if (d != null) return d;
        }
        return i.parent == null ? null : declares(i.parent, name, desc);
    }

    static boolean serializable(String name) {
        Info i = INDEX.get(name);
        if (i == null) {
            try {
                return java.io.Serializable.class.isAssignableFrom(Class.forName(name.replace('/', '.'), false, ClassLoader.getPlatformClassLoader()));
            } catch (Throwable e) {
                return false;
            }
        }
        return i.parent != null && serializable(i.parent) || i.interfaces.stream().anyMatch(Instrument::serializable);
    }

    static final class Table {
        final Map<String, Integer> ids = new HashMap<>();
        final List<String> rows = new ArrayList<>();
        int at = next;

        int id(String row) {
            Integer i = ids.get(row);
            if (i == null) {
                ids.put(row, i = at++);
                rows.add(i + "\t" + row);
            }
            return i;
        }
    }

    static byte[] transform(byte[] bytes, Info info, int level) throws IllegalAccessException {
        ClassNode cn = new ClassNode();
        ClassReader reader = new ClassReader(bytes);
        reader.accept(cn, ClassReader.EXPAND_FRAMES);
        Table t = new Table();
        t.rows.add("K\t" + cn.name + "\t" + cn.sourceFile + "\t" + (info.test ? "T" : "P"));
        if (data && (cn.access & (ACC_INTERFACE | ACC_ENUM)) == 0 && serializable(cn.name)) keepVersion(cn);
        if (data)
            for (FieldNode f : new ArrayList<>(cn.fields))
                if (followed(f.access, f.name))
                    cn.fields.add(new FieldNode(ACC_PUBLIC | ACC_SYNTHETIC | ((f.access & ACC_STATIC) != 0 ? ACC_STATIC : ACC_TRANSIENT) | (info.isInterface ? ACC_FINAL : 0), SHADOW + f.name, "I", null, null));
        for (MethodNode m : cn.methods) {
            if ((m.access & (ACC_ABSTRACT | ACC_NATIVE)) != 0) continue;
            boolean made = (m.access & (ACC_SYNTHETIC | ACC_BRIDGE)) != 0 && !m.name.startsWith("lambda$");
            if (level >= 2) new Data(cn, m, t, made && m.name.startsWith("access$"), level).run();
            if (level >= 1 && !made) calls(cn, m, t);
        }
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        cn.accept(w);
        byte[] out = w.toByteArray();
        next = t.at;
        t.rows.forEach(table::println);
        return out;
    }

    /** The added fields would change the computed version of a serializable class. */
    static void keepVersion(ClassNode cn) throws IllegalAccessException {
        if (cn.fields.stream().anyMatch(f -> f.name.equals("serialVersionUID"))) return;
        ClassNode copy = new ClassNode();
        Map<java.lang.reflect.Field, Object> hidden = new HashMap<>();      // attributes of later versions of Java, which this visitor does not take
        for (java.lang.reflect.Field f : ClassNode.class.getFields())
            if (f.getName().matches("(nest|permitted|record).*")) {
                hidden.put(f, f.get(cn));
                f.set(cn, null);
            }
        cn.accept(new SerialVersionUIDAdder(ASM6, copy) { });
        for (Map.Entry<java.lang.reflect.Field, Object> e : hidden.entrySet()) e.getKey().set(cn, e.getValue());
        for (FieldNode f : copy.fields) if (f.name.equals("serialVersionUID")) cn.fields.add(f);
    }

    static boolean followed(int access, String name) {
        return (access & ACC_SYNTHETIC) == 0 && !name.startsWith(SHADOW) && !name.equals("serialVersionUID");
    }

    static MethodInsnNode rt(String name, String desc) {
        return new MethodInsnNode(INVOKESTATIC, RT, name, desc, false);
    }

    static AbstractInsnNode number(int n) {
        return new LdcInsnNode(n);
    }

    static String place(ClassNode cn, MethodNode m, Object line) {
        return cn.name + "\t" + m.name + "\t" + m.desc + "\t" + line;
    }

    /** A frame names an object under construction by the label of its NEW: such a label gets no code between it and the NEW. */
    static Set<LabelNode> pin(MethodNode m) {
        Map<LabelNode, LabelNode> pinned = new HashMap<>();
        for (AbstractInsnNode n : m.instructions.toArray())
            if (n instanceof FrameNode)
                for (List<Object> types : java.util.Arrays.asList(((FrameNode) n).local, ((FrameNode) n).stack))
                    for (int i = 0; types != null && i < types.size(); i++)
                        if (types.get(i) instanceof LabelNode) {
                            LabelNode old = (LabelNode) types.get(i), fresh = pinned.get(old);
                            if (fresh == null) {
                                AbstractInsnNode at = old;
                                while (at.getOpcode() < 0) at = at.getNext();
                                pinned.put(old, fresh = new LabelNode());
                                m.instructions.insertBefore(at, fresh);
                            }
                            List<Object> changed = new ArrayList<>(types);
                            changed.set(i, fresh);
                            types = types == ((FrameNode) n).local ? (((FrameNode) n).local = changed) : (((FrameNode) n).stack = changed);
                        }
        return new HashSet<>(pinned.values());
    }

    /** Puts code in front of the next instruction after n. */
    static void insertAfter(MethodNode m, AbstractInsnNode n, InsnList code, Set<LabelNode> pinned) {
        while (n.getNext() != null && n.getNext().getOpcode() < 0 && !pinned.contains(n.getNext())) n = n.getNext();
        m.instructions.insert(n, code);
    }

    // ---------- calls ----------
    static void calls(ClassNode cn, MethodNode m, Table t) {
        Set<LabelNode> pinned = pin(m);
        Set<Integer> lines = new TreeSet<>();
        for (AbstractInsnNode n : m.instructions.toArray()) if (n instanceof LineNumberNode) lines.add(((LineNumberNode) n).line);
        boolean parts = m.name.equals("<init>") || m.name.equals("<clinit>");
        int id = t.id("M\t" + place(cn, m, lines.stream().map(String::valueOf).collect(Collectors.joining(","))));
        if (parts)
            for (AbstractInsnNode n : m.instructions.toArray())
                if (n instanceof LineNumberNode) {
                    InsnList l = new InsnList();
                    l.add(number(id));
                    l.add(number(t.id("L\t" + place(cn, m, ((LineNumberNode) n).line))));
                    l.add(rt("move", "(II)V"));
                    insertAfter(m, n, l, pinned);
                }
        Set<LabelNode> handlers = new HashSet<>();
        for (TryCatchBlockNode b : m.tryCatchBlocks) handlers.add(b.handler);
        for (LabelNode h : handlers) insertAfter(m, h, hook(id, "caught"), pinned);
        for (AbstractInsnNode n : m.instructions.toArray())
            if (n.getOpcode() >= IRETURN && n.getOpcode() <= RETURN) m.instructions.insertBefore(n, hook(id, "exit"));
        InsnList head = hook(id, "enter");
        if (m.name.equals("<init>")) {
            m.instructions.insert(head);
            return;
        }
        LabelNode start = new LabelNode(), end = new LabelNode();
        head.add(start);
        m.instructions.insert(head);
        m.instructions.add(end);
        List<Object> locals = new ArrayList<>();
        if ((m.access & ACC_STATIC) == 0) locals.add(cn.name);
        for (Type a : Type.getArgumentTypes(m.desc)) locals.add(frameType(a));
        if ((cn.version & 0xffff) >= 50) m.instructions.add(new FrameNode(F_NEW, locals.size(), locals.toArray(), 1, new Object[] {"java/lang/Throwable"}));
        m.instructions.add(hook(id, "exit"));
        m.instructions.add(new InsnNode(ATHROW));
        m.tryCatchBlocks.add(new TryCatchBlockNode(start, end, end, null));
    }

    static InsnList hook(int id, String name) {
        InsnList l = new InsnList();
        l.add(number(id));
        l.add(rt(name, "(I)V"));
        return l;
    }

    static Object frameType(Type t) {
        switch (t.getSort()) {
            case Type.BOOLEAN: case Type.BYTE: case Type.CHAR: case Type.SHORT: case Type.INT:
                return INTEGER;
            case Type.LONG:
                return LONG;
            case Type.FLOAT:
                return FLOAT;
            case Type.DOUBLE:
                return DOUBLE;
            default:
                return t.getInternalName();
        }
    }

    // ---------- data ----------
    static final Set<String> PUT = Set.of("add", "addFirst", "addLast", "offer", "offerFirst", "offerLast", "push", "addElement"),
            TAKE = Set.of("get", "remove", "elementAt"),
            NEXT = Set.of("next", "previous", "nextElement", "getKey", "getValue", "poll", "pollFirst", "pollLast", "peek", "peekFirst", "peekLast", "pop", "element", "remove", "removeFirst",
                    "removeLast", "getFirst", "getLast", "firstElement", "lastElement", "first", "last", "firstKey", "lastKey", "firstEntry", "lastEntry", "pollFirstEntry", "pollLastEntry"),
            VIEW = Set.of("iterator", "listIterator", "descendingIterator", "entrySet", "keySet", "values", "elements", "keys", "descendingMap", "descendingSet", "navigableKeySet", "descendingKeySet");

    static final class Data {
        final ClassNode cn;
        final MethodNode m;
        final Table t;
        final boolean accessor;
        final int level;
        int line;

        Data(ClassNode cn, MethodNode m, Table t, boolean accessor, int level) {
            this.cn = cn;
            this.m = m;
            this.t = t;
            this.accessor = accessor;
            this.level = level;
        }

        AbstractInsnNode site(String kind, String field) {
            return number(t.id(kind + "\t" + place(cn, m, line) + "\t" + field));
        }

        void add(InsnList l, Object... xs) {
            for (Object x : xs) l.add(x instanceof Integer ? new InsnNode((Integer) x) : (AbstractInsnNode) x);
        }

        /** Number of the place that reads or writes the field; in a method made for nested classes the place is its caller. */
        void where(InsnList l, String kind, String field) {
            l.add(site(kind, field));
            if (accessor) l.add(rt("viaSite", "(I)I"));
        }

        void run() {
            List<String> fresh = new ArrayList<>();          // classes of NEW without their constructor call yet
            for (AbstractInsnNode n : m.instructions.toArray()) {
                if (n instanceof LineNumberNode) line = ((LineNumberNode) n).line;
                else if (n instanceof FieldInsnNode) field((FieldInsnNode) n);
                else if (n instanceof TypeInsnNode && n.getOpcode() == NEW) fresh.add(((TypeInsnNode) n).desc);
                else if (n instanceof MethodInsnNode) {
                    MethodInsnNode c = (MethodInsnNode) n;
                    boolean made = c.name.equals("<init>") && fresh.remove(c.owner);
                    if (c.getOpcode() == INVOKESTATIC && c.name.startsWith("access$") && INDEX.containsKey(c.owner)) {
                        InsnList l = new InsnList();
                        add(l, number(t.id("U\t" + place(cn, m, line))), rt("via", "(I)V"));
                        m.instructions.insertBefore(n, l);
                    } else if (level >= 3) call(c, made);
                } else if (level >= 3 && !accessor && n instanceof InsnNode) array(n);
            }
        }

        void field(FieldInsnNode f) {
            String owner = declares(f.owner, f.name, f.desc);
            if (owner == null) return;
            int access = INDEX.get(owner).fields.get(f.name + " " + f.desc), op = f.getOpcode();
            String field = owner + "." + f.name;
            InsnList l = new InsnList();
            if ((access & ACC_SYNTHETIC) != 0) {
                if (op == GETFIELD && f.name.startsWith("val$")) {
                    add(l, ICONST_0, site("Vr", field), rt("read", "(II)V"));
                    m.instructions.insertBefore(f, l);
                }
                return;
            }
            if (!followed(access, f.name)) return;
            String shadow = SHADOW + f.name;
            if (op == GETSTATIC) {
                l.add(new FieldInsnNode(GETSTATIC, f.owner, shadow, "I"));
                where(l, "Sr", field);
                l.add(rt("read", "(II)V"));
            } else if (op == GETFIELD) {
                add(l, DUP, new FieldInsnNode(GETFIELD, f.owner, shadow, "I"));
                where(l, "Fr", field);
                l.add(rt("read", "(II)V"));
            } else if (op == PUTSTATIC) {
                where(l, "Sw", field);
                l.add(new FieldInsnNode(PUTSTATIC, f.owner, shadow, "I"));
            } else {
                if (Type.getType(f.desc).getSize() == 2) add(l, DUP2_X1, POP2, DUP_X2);
                else add(l, DUP2, POP);
                where(l, "Fw", field);
                l.add(new FieldInsnNode(PUTFIELD, f.owner, shadow, "I"));
            }
            m.instructions.insertBefore(f, l);
        }

        void array(AbstractInsnNode n) {
            int op = n.getOpcode();
            InsnList l = new InsnList();
            if (op >= IALOAD && op <= SALOAD) add(l, DUP2, site("Ar", ""), rt("aload", "(" + OBJECT + "II)V"));
            else if (op == LASTORE || op == DASTORE) add(l, DUP2_X2, POP2, DUP2_X2, site("Aw", ""), rt("astore", "(" + OBJECT + "II)V"));
            else if (op >= IASTORE && op <= SASTORE) add(l, DUP_X2, POP, DUP2_X1, site("Aw", ""), rt("astore", "(" + OBJECT + "II)V"));
            else return;
            m.instructions.insertBefore(n, l);
        }

        void call(MethodInsnNode c, boolean made) {
            InsnList before = new InsnList(), after = new InsnList();
            String o = c.owner, args = c.desc.substring(0, c.desc.indexOf(')') + 1), result = c.desc.substring(args.length()), key = c.name + args;
            String two = "(" + OBJECT + OBJECT + "I)V";
            if (o.equals("java/lang/System") && c.name.equals("arraycopy")) {
                m.instructions.insertBefore(c, site("Aw", "copy"));
                m.instructions.set(c, rt("arraycopy", "(" + OBJECT + "I" + OBJECT + "III)V"));
                return;
            } else if (o.startsWith("[") && c.name.equals("clone")) {
                add(before, DUP);
                add(after, DUP_X1, site("Aw", "copy"), rt("cloned", two));
            } else if (o.equals("java/util/Arrays") && c.name.equals("copyOf") && args.endsWith("I)")) {
                add(before, DUP2);
                add(after, DUP_X2, SWAP, POP, site("Aw", "copy"), rt("cloned", two));
            } else if (o.equals("java/util/Arrays") && c.name.equals("fill") && Type.getArgumentTypes(c.desc).length == 2 && Type.getArgumentTypes(c.desc)[1].getSize() == 1) {
                add(before, DUP2, POP, site("Aw", "fill"), rt("filled", "(" + OBJECT + "I)V"));
            } else if (o.equals("java/util/Collections") && Type.getArgumentTypes(c.desc).length == 1 && (c.name.startsWith("unmodifiable") || c.name.startsWith("synchronized"))) {
                add(before, DUP);
                add(after, DUP_X1, rt("view", "(" + OBJECT + OBJECT + ")V"));
            } else if (o.equals("java/lang/StringBuilder") || o.equals("java/lang/StringBuffer")) {
                if ((c.name.equals("append") || c.name.equals("insert")) && (args.endsWith(OBJECT + ")") || args.endsWith("Ljava/lang/CharSequence;)") || args.endsWith("Ljava/lang/StringBuffer;)")))
                    add(before, DUP, site("Br", "append"), rt("built", "(" + OBJECT + "I)V"));
                if (c.name.equals("append") || c.name.equals("insert")) add(after, DUP, site("Bw", ""), rt("appended", "(" + OBJECT + "I)V"));
                else if (c.name.equals("delete") || c.name.equals("deleteCharAt") || c.name.equals("replace")) add(after, DUP, rt("cut", "(" + OBJECT + ")V"));
                else if (c.name.equals("setLength")) add(before, DUP2, POP, rt("cut", "(" + OBJECT + ")V"));
                else if (key.equals("toString()")) add(before, DUP, site("Br", ""), rt("built", "(" + OBJECT + "I)V"));
            } else if (o.equals("java/lang/String") && key.equals("valueOf(" + OBJECT + ")")) {
                add(before, DUP, site("Br", "valueOf"), rt("built", "(" + OBJECT + "I)V"));
            } else if (o.startsWith("java/util/") && c.getOpcode() != INVOKESTATIC && !accessor) {
                boolean object = result.equals(OBJECT) || result.equals("Ljava/util/Map$Entry;");
                if (PUT.contains(c.name) && args.equals("(" + OBJECT + ")")) add(before, DUP2, site("Cw", c.name), rt("put", two));
                else if ((c.name.equals("add") || c.name.equals("set")) && args.equals("(I" + OBJECT + ")")) last(before, c.name);
                else if ((c.name.equals("put") || c.name.equals("putIfAbsent")) && args.equals("(" + OBJECT + OBJECT + ")")) {
                    add(before, DUP_X2, POP, DUP2_X1, site("Cw", c.name), rt("put", two));
                    last(before, c.name);
                } else if (key.equals("addAll(Ljava/util/Collection;)") || key.equals("putAll(Ljava/util/Map;)")) add(before, DUP2, site("Cw", c.name), rt("putAll", two));
                else if (TAKE.contains(c.name) && object && (args.equals("(" + OBJECT + ")") || args.equals("(I)"))) {
                    add(before, DUP2);
                    add(after, DUP_X2, SWAP, POP, site("Cr", c.name), rt("got", two));
                } else if (NEXT.contains(c.name) && object && args.equals("()")) {
                    add(before, DUP);
                    add(after, DUP_X1, site("Cr", c.name), rt("got", two));
                } else if (VIEW.contains(c.name) && args.equals("()") && result.startsWith("Ljava/util/")) {
                    add(before, DUP);
                    add(after, DUP_X1, rt("view", "(" + OBJECT + OBJECT + ")V"));
                } else if (made && (args.equals("(Ljava/util/Collection;)") || args.equals("(Ljava/util/Map;)"))) {
                    add(before, DUP, rt("source", "(" + OBJECT + ")V"));
                    add(after, DUP, site("Cw", "new"), rt("made", "(" + OBJECT + "I)V"));
                } else if (key.equals("toArray()")) {
                    add(before, DUP);
                    add(after, DUP_X1, site("Aw", "toArray"), rt("toArray", two));
                } else if (key.equals("toArray([" + OBJECT + ")")) {
                    add(before, DUP2);
                    add(after, DUP_X2, SWAP, POP, site("Aw", "toArray"), rt("toArray", two));
                }
            }
            if (before.size() > 0) m.instructions.insertBefore(c, before);
            if (after.size() > 0) m.instructions.insert(c, after);
        }

        /** The stack is c, i, x: x is put into c. */
        void last(InsnList l, String name) {
            add(l, DUP_X2, POP, DUP2_X1, POP, SWAP, DUP_X1, site("Cw", name), rt("put", "(" + OBJECT + OBJECT + "I)V"));
        }
    }
}
