package rca;

import java.io.IOException;
import java.io.PrintWriter;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.AccessController;
import java.security.PrivilegedAction;
import java.security.ProtectionDomain;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLongArray;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassVisitor;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.Handle;
import jdk.internal.org.objectweb.asm.Label;
import jdk.internal.org.objectweb.asm.MethodVisitor;
import jdk.internal.org.objectweb.asm.Opcodes;

/** Counts invocation attempts at each bytecode call site in the aggregation package. */
public final class CallSiteAgent {
    private static final String PACKAGE = "org/opensearch/search/aggregations/";
    private static final ClassLoader LOADER = CallSiteAgent.class.getClassLoader();
    private static final int DEFAULT_PORT = 6302;
    private static final int DEFAULT_CAPACITY = 262144;
    private static final List<String> SITES = new ArrayList<>();
    private static final List<String> ERRORS = new ArrayList<>();
    private static AtomicLongArray counters;

    public static void premain(String arguments, Instrumentation instrumentation) throws IOException {
        int port = DEFAULT_PORT;
        int capacity = DEFAULT_CAPACITY;
        if (arguments != null && !arguments.isEmpty()) {
            for (String option : arguments.split(",", -1)) {
                String[] pair = option.split("=", -1);
                if (pair.length != 2) {
                    throw new IllegalArgumentException("Expected name=value: " + option);
                }
                switch (pair[0]) {
                    case "port": port = Integer.parseInt(pair[1]); break;
                    case "capacity": capacity = Integer.parseInt(pair[1]); break;
                    default: throw new IllegalArgumentException("Unknown option: " + pair[0]);
                }
            }
        }
        if (port < 1 || port > 65535 || capacity < 1 || capacity > 1048576) {
            throw new IllegalArgumentException("Invalid port or counter capacity");
        }
        counters = new AtomicLongArray(capacity);
        ServerSocket server = new ServerSocket(port, 1, InetAddress.getByName("127.0.0.1"));
        Thread listener = new Thread(() -> serve(server), "aggregation-call-sites");
        listener.setDaemon(true);
        listener.start();
        instrumentation.addTransformer(new Transformer());
    }

    public static void main(String[] args) throws IOException {
        if (args.length > 1) {
            throw new IllegalArgumentException("Usage: CallSiteAgent [port]");
        }
        int port = args.length == 1 ? Integer.parseInt(args[0]) : DEFAULT_PORT;
        try (Socket client = new Socket("127.0.0.1", port)) {
            client.getInputStream().transferTo(System.out);
        }
    }

    private static void serve(ServerSocket server) {
        while (true) {
            try (Socket client = server.accept();
                 PrintWriter out = new PrintWriter(client.getOutputStream(), false, StandardCharsets.UTF_8)) {
                synchronized (SITES) {
                    out.println("callsites\t" + SITES.size());
                    for (String error : ERRORS) {
                        out.println("error\t" + error);
                    }
                    // Query work must stop before a snapshot. This is not a global atomic reset.
                    for (int i = 0; i < SITES.size(); i++) {
                        long count = counters.getAndSet(i, 0);
                        if (count > 0) {
                            out.println(count + "\t" + SITES.get(i));
                        }
                    }
                    out.println("end");
                }
            } catch (IOException e) {
                throw new IllegalStateException("Cannot serve call-site snapshot", e);
            }
        }
    }

    public static void hit(int slot) {
        counters.incrementAndGet(slot);
    }

    private static String quote(String value) {
        if (value == null) {
            return "null";
        }
        StringBuilder out = new StringBuilder("\"");
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '\\' || c == '"') {
                out.append('\\').append(c);
            } else if (c < 32) {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        return out.append('"').toString();
    }

    private static String opcodeName(int opcode) {
        switch (opcode) {
            case Opcodes.INVOKEVIRTUAL: return "INVOKEVIRTUAL";
            case Opcodes.INVOKEINTERFACE: return "INVOKEINTERFACE";
            case Opcodes.INVOKESTATIC: return "INVOKESTATIC";
            case Opcodes.INVOKESPECIAL: return "INVOKESPECIAL";
            case Opcodes.INVOKEDYNAMIC: return "INVOKEDYNAMIC";
            default: throw new IllegalArgumentException("Not an invocation opcode: " + opcode);
        }
    }

    private static final class Transformer implements ClassFileTransformer {
        @Override
        public byte[] transform(ClassLoader loader, String owner, Class<?> previous, ProtectionDomain domain, byte[] input) {
            if (loader != LOADER || owner == null || !owner.startsWith(PACKAGE)) {
                return null;
            }
            try {
                return AccessController.doPrivileged((PrivilegedAction<byte[]>) () -> instrument(owner, input));
            } catch (RuntimeException | LinkageError e) {
                synchronized (SITES) {
                    ERRORS.add(owner + " " + e.toString().replace('\t', ' ').replace('\n', ' ').replace('\r', ' '));
                }
                return null;
            }
        }

        private byte[] instrument(String owner, byte[] input) {
            synchronized (SITES) {
                // Reserve IDs within one transform. Publish them only if the transform succeeds.
                int base = SITES.size();
                List<String> added = new ArrayList<>();
                ClassReader reader = new ClassReader(input);
                ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
                reader.accept(new ClassVisitor(Opcodes.ASM8, writer) {
                    private String source;

                    @Override
                    public void visitSource(String file, String debug) {
                        source = file;
                        super.visitSource(file, debug);
                    }

                    @Override
                    public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] errors) {
                        MethodVisitor original = super.visitMethod(access, name, descriptor, signature, errors);
                        return new MethodVisitor(Opcodes.ASM8, original) {
                            private int line = -1;
                            private int ordinal;

                            @Override
                            public void visitLineNumber(int number, Label start) {
                                line = number;
                                super.visitLineNumber(number, start);
                            }

                            private void beforeCall(int opcode, String callee, Handle bootstrap) {
                                int slot = base + added.size();
                                if (slot >= counters.length()) {
                                    throw new IllegalStateException("Too many instrumented call sites; capacity=" + counters.length());
                                }
                                String metadata = "{\"caller\":" + quote(owner + "#" + name + descriptor)
                                    + ",\"source\":" + quote(source)
                                    + ",\"line\":" + line + ",\"ordinal\":" + ordinal++
                                    + ",\"opcode\":" + quote(opcodeName(opcode))
                                    + ",\"callee\":" + quote(callee);
                                if (bootstrap != null) {
                                    metadata += ",\"bootstrap\":" + quote(bootstrap.getOwner() + "#" + bootstrap.getName() + bootstrap.getDesc());
                                }
                                added.add(metadata + "}");
                                // The pair leaves the original operand stack unchanged, including wide arguments.
                                super.visitLdcInsn(slot);
                                super.visitMethodInsn(Opcodes.INVOKESTATIC, "rca/CallSiteAgent", "hit", "(I)V", false);
                            }

                            @Override
                            public void visitMethodInsn(int opcode, String targetOwner, String targetName, String targetDescriptor,
                                                        boolean isInterface) {
                                beforeCall(opcode, targetOwner + "#" + targetName + targetDescriptor, null);
                                super.visitMethodInsn(opcode, targetOwner, targetName, targetDescriptor, isInterface);
                            }

                            @Override
                            public void visitInvokeDynamicInsn(String targetName, String targetDescriptor, Handle bootstrap, Object... args) {
                                beforeCall(Opcodes.INVOKEDYNAMIC, "<dynamic>#" + targetName + targetDescriptor, bootstrap);
                                super.visitInvokeDynamicInsn(targetName, targetDescriptor, bootstrap, args);
                            }
                        };
                    }
                }, 0);
                byte[] result = writer.toByteArray();
                SITES.addAll(added);
                return result;
            }
        }
    }
}
