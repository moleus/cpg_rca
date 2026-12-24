import java.io.File;
import java.io.PrintWriter;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.ProtectionDomain;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.jar.JarFile;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.Handle;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.Type;
import jdk.internal.org.objectweb.asm.tree.*;

public final class Agent {
    public static void premain(String conf, Instrumentation inst) throws Exception {
        if (conf == null || !new File(conf, "prod").exists()) return;
        File self = new File(Agent.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        inst.appendToBootstrapClassLoaderSearch(new JarFile(new File(self.getParentFile(), "rt.jar")));
        Module base = Object.class.getModule();
        Set<Module> me = Collections.singleton(Agent.class.getModule());
        inst.redefineModule(base, Collections.emptySet(),
                Map.of("jdk.internal.org.objectweb.asm", me, "jdk.internal.org.objectweb.asm.tree", me),
                Collections.emptyMap(), Collections.emptySet(), Collections.emptyMap());
        Start.run(conf, inst);
    }

    static final class Start {
        static void run(String conf, Instrumentation inst) throws Exception {
            Set<String> prod = lines(conf, "prod"), test = lines(conf, "test"), skip = lines(conf, "skip");
            String out = new String(Files.readAllBytes(Paths.get(conf, "out"))).trim();
            Class<?> rt = Class.forName("rt.Rt", true, null);
            java.lang.reflect.Method dump = rt.getMethod("dump", String.class);
            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                try {
                    dump.invoke(null, out);
                } catch (Exception e) {
                    e.printStackTrace();
                }
            }));
            boolean trace = new File(conf, "trace").exists();
            rt.getMethod("configure", boolean.class, Set.class).invoke(null, trace, lines(conf, "targets"));
            java.lang.reflect.Method register = rt.getMethod("register", String.class);
            inst.addTransformer(new Transformer(prod, test, skip, register, trace));
        }
    }

    static Set<String> lines(String dir, String name) throws Exception {
        Path p = Paths.get(dir, name);
        return Files.exists(p) ? new HashSet<>(Files.readAllLines(p)) : new HashSet<>();
    }

    static final class Transformer implements ClassFileTransformer {
        final Set<String> prod, test, skip;
        final java.lang.reflect.Method register;
        final boolean trace;

        Transformer(Set<String> prod, Set<String> test, Set<String> skip, java.lang.reflect.Method register, boolean trace) {
            this.trace = trace;
            this.prod = prod;
            this.test = test;
            this.skip = skip;
            this.register = register;
        }

        @Override
        public byte[] transform(ClassLoader loader, String name, Class<?> c, ProtectionDomain pd, byte[] bytes) {
            if (name == null || loader == null) return null;
            int dollar = name.indexOf('$');
            String top = (dollar < 0 ? name : name.substring(0, dollar)).replace('/', '.');
            boolean isProd = prod.contains(top), isTest = !isProd && test.contains(top);
            if (!isProd && !isTest) return null;
            try {
                Class.forName("rt.Rt", false, loader);
            } catch (ClassNotFoundException e) {
                System.err.println("RTFAIL no runtime visible to " + loader.getClass().getName() + " for " + name);
                return null;
            }
            try {
                ClassNode cn = new ClassNode();
                new ClassReader(bytes).accept(cn, ClassReader.EXPAND_FRAMES);
                for (MethodNode m : cn.methods) {
                    if ((m.access & (Opcodes.ACC_ABSTRACT | Opcodes.ACC_NATIVE)) != 0) continue;
                    if (isProd) production(cn, m);
                    else testMethod(cn, m);
                }
                ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
                cn.accept(w);
                return w.toByteArray();
            } catch (Throwable t) {
                System.err.println("RTFAIL " + name + " " + t);
                return null;
            }
        }

        static MethodInsnNode call(String name, String desc) {
            return new MethodInsnNode(Opcodes.INVOKESTATIC, "rt/Rt", name, desc, false);
        }

        void testMethod(ClassNode cn, MethodNode m) {
            boolean annotated = m.visibleAnnotations != null
                    && m.visibleAnnotations.stream().anyMatch(a -> a.desc.equals("Lorg/junit/Test;"));
            boolean junit3 = m.name.startsWith("test") && m.desc.equals("()V") && (m.access & Opcodes.ACC_PUBLIC) != 0;
            String id = cn.name.replace('/', '.') + "." + m.name;
            InsnList head = new InsnList();
            if (skip.contains(id) && m.desc.endsWith(")V")) {
                head.add(new LdcInsnNode(id));
                head.add(call("skipped", "(Ljava/lang/String;)V"));
                head.add(new InsnNode(Opcodes.RETURN));
                m.instructions.clear();
                m.tryCatchBlocks.clear();
                m.localVariables = null;
                m.instructions.add(head);
                return;
            }
            if (annotated || junit3) {
                head.add(call("testStart", "()V"));
                if (trace) {
                    for (AbstractInsnNode n : m.instructions.toArray()) {
                        int op = n.getOpcode();
                        if (op >= Opcodes.IRETURN && op <= Opcodes.RETURN) m.instructions.insertBefore(n, call("testExit", "()V"));
                    }
                    head.add(call("testEnter", "()V"));
                    LabelNode start = new LabelNode(), end = new LabelNode();
                    head.add(start);
                    m.instructions.insert(head);
                    m.instructions.add(end);
                    List<Object> locals = new ArrayList<>();
                    if ((m.access & Opcodes.ACC_STATIC) == 0) locals.add(cn.name);
                    for (Type a : Type.getArgumentTypes(m.desc)) locals.add(frameType(a));
                    if ((cn.version & 0xffff) >= 50)
                        m.instructions.add(new FrameNode(Opcodes.F_NEW, locals.size(), locals.toArray(), 1, new Object[] {"java/lang/Throwable"}));
                    m.instructions.add(call("testExit", "()V"));
                    m.instructions.add(new InsnNode(Opcodes.ATHROW));
                    m.tryCatchBlocks.add(new TryCatchBlockNode(start, end, end, null));
                    return;
                }
                m.instructions.insert(head);
            }
        }

        void production(ClassNode cn, MethodNode m) throws Exception {
            if ((m.access & Opcodes.ACC_BRIDGE) != 0) return;
            if ((m.access & Opcodes.ACC_SYNTHETIC) != 0 && !m.name.startsWith("lambda$")) return;
            int id = (Integer) register.invoke(null, cn.name + " " + m.name + " " + m.desc);
            Set<LabelNode> handlers = new HashSet<>();
            for (TryCatchBlockNode t : m.tryCatchBlocks) handlers.add(t.handler);
            for (LabelNode h : handlers) {
                AbstractInsnNode n = h;
                while (n != null && n.getOpcode() < 0) n = n.getNext();
                if (n != null) m.instructions.insertBefore(n, hook(id, "caught"));
            }
            for (AbstractInsnNode n : m.instructions.toArray()) {
                int op = n.getOpcode();
                if (op >= Opcodes.IRETURN && op <= Opcodes.RETURN) m.instructions.insertBefore(n, hook(id, "exit"));
            }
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
            if ((m.access & Opcodes.ACC_STATIC) == 0) locals.add(cn.name);
            for (Type a : Type.getArgumentTypes(m.desc)) locals.add(frameType(a));
            if ((cn.version & 0xffff) >= 50)
                m.instructions.add(new FrameNode(Opcodes.F_NEW, locals.size(), locals.toArray(), 1, new Object[] {"java/lang/Throwable"}));
            m.instructions.add(new InsnNode(Opcodes.DUP));
            m.instructions.add(new LdcInsnNode(id));
            m.instructions.add(call("thrown", "(Ljava/lang/Throwable;I)V"));
            m.instructions.add(new InsnNode(Opcodes.ATHROW));
            m.tryCatchBlocks.add(new TryCatchBlockNode(start, end, end, null));
        }

        static InsnList hook(int id, String name) {
            InsnList l = new InsnList();
            l.add(new LdcInsnNode(id));
            l.add(call(name, "(I)V"));
            return l;
        }

        static Object frameType(Type t) {
            switch (t.getSort()) {
                case Type.BOOLEAN:
                case Type.BYTE:
                case Type.CHAR:
                case Type.SHORT:
                case Type.INT:
                    return Opcodes.INTEGER;
                case Type.LONG:
                    return Opcodes.LONG;
                case Type.FLOAT:
                    return Opcodes.FLOAT;
                case Type.DOUBLE:
                    return Opcodes.DOUBLE;
                default:
                    return t.getInternalName();
            }
        }
    }

    // Offline mode: java --add-exports ... Agent <classesDir> <out.tsv>
    public static void main(String[] args) throws Exception {
        List<Path> files;
        try (Stream<Path> s = Files.walk(Paths.get(args[0]))) {
            files = s.filter(p -> p.toString().endsWith(".class")).sorted().collect(Collectors.toList());
        }
        try (PrintWriter w = new PrintWriter(args[1], "UTF-8")) {
            for (Path p : files) {
                ClassNode cn = new ClassNode();
                new ClassReader(Files.readAllBytes(p)).accept(cn, ClassReader.SKIP_FRAMES);
                w.println("C\t" + cn.name + "\t" + cn.superName + "\t" + String.join(",", cn.interfaces) + "\t" + cn.sourceFile);
                for (MethodNode m : cn.methods) {
                    List<Integer> ls = new ArrayList<>();
                    for (AbstractInsnNode n : m.instructions.toArray()) if (n instanceof LineNumberNode) ls.add(((LineNumberNode) n).line);
                    String key = cn.name + " " + m.name + " " + m.desc;
                    w.println("M\t" + key + "\t" + m.access + "\t" + ls.stream().map(String::valueOf).collect(Collectors.joining(",")));
                    int line = 0;
                    for (AbstractInsnNode n : m.instructions.toArray()) {
                        if (n instanceof LineNumberNode) line = ((LineNumberNode) n).line;
                        else if (n instanceof MethodInsnNode) {
                            MethodInsnNode i = (MethodInsnNode) n;
                            w.println("I\t" + key + "\t" + line + "\t" + i.getOpcode() + "\t" + i.owner + "\t" + i.name + "\t" + i.desc);
                        } else if (n instanceof InvokeDynamicInsnNode) {
                            for (Object a : ((InvokeDynamicInsnNode) n).bsmArgs) {
                                if (a instanceof Handle && ((Handle) a).getTag() >= Opcodes.H_INVOKEVIRTUAL) {
                                    Handle h = (Handle) a;
                                    w.println("I\t" + key + "\t" + line + "\t" + Opcodes.INVOKESTATIC + "\t" + h.getOwner() + "\t" + h.getName() + "\t" + h.getDesc());
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
