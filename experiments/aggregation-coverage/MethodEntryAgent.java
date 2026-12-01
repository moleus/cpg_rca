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
import jdk.internal.org.objectweb.asm.MethodVisitor;
import jdk.internal.org.objectweb.asm.Opcodes;

/** Counts method entries in the aggregation package and exports a resettable snapshot. */
public final class MethodEntryAgent {
    private static final String PACKAGE = "org/opensearch/search/aggregations/";
    private static final ClassLoader LOADER = MethodEntryAgent.class.getClassLoader();
    private static final int PORT = 6301;
    private static final List<String> METHODS = new ArrayList<>();
    private static final List<String> ERRORS = new ArrayList<>();
    private static final AtomicLongArray COUNTERS = new AtomicLongArray(65536);

    public static void premain(String arguments, Instrumentation instrumentation) throws IOException {
        ServerSocket server = new ServerSocket(PORT, 1, InetAddress.getByName("127.0.0.1"));
        Thread listener = new Thread(() -> serve(server), "aggregation-method-entry");
        listener.setDaemon(true);
        listener.start();
        instrumentation.addTransformer(new Transformer());
    }

    public static void main(String[] args) throws IOException {
        try (Socket client = new Socket("127.0.0.1", PORT)) {
            client.getInputStream().transferTo(System.out);
        }
    }

    private static void serve(ServerSocket server) {
        while (true) {
            try (Socket client = server.accept();
                 PrintWriter out = new PrintWriter(client.getOutputStream(), false, StandardCharsets.UTF_8)) {
                synchronized (METHODS) {
                    out.println("methods\t" + METHODS.size());
                    for (String error : ERRORS) {
                        out.println("error\t" + error);
                    }
                    for (int i = 0; i < METHODS.size(); i++) {
                        long count = COUNTERS.getAndSet(i, 0);
                        if (count > 0) {
                            out.println(count + "\t" + METHODS.get(i));
                        }
                    }
                    out.println("end");
                }
            } catch (IOException e) {
                throw new IllegalStateException("Cannot serve method-entry snapshot", e);
            }
        }
    }

    private static int register(String method) {
        synchronized (METHODS) {
            int slot = METHODS.size();
            if (slot >= COUNTERS.length()) {
                throw new IllegalStateException("Too many instrumented methods");
            }
            METHODS.add(method);
            return slot;
        }
    }

    public static void hit(int slot) {
        COUNTERS.incrementAndGet(slot);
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
                synchronized (METHODS) {
                    ERRORS.add(owner + " " + e);
                }
                return null;
            }
        }

        private byte[] instrument(String owner, byte[] input) {
            ClassReader reader = new ClassReader(input);
            ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
            reader.accept(new ClassVisitor(Opcodes.ASM8, writer) {
                @Override
                public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] errors) {
                    MethodVisitor original = super.visitMethod(access, name, descriptor, signature, errors);
                    return new MethodVisitor(Opcodes.ASM8, original) {
                        @Override
                        public void visitCode() {
                            super.visitCode();
                            super.visitLdcInsn(register(owner + "#" + name + descriptor));
                            super.visitMethodInsn(Opcodes.INVOKESTATIC, "rca/MethodEntryAgent", "hit", "(I)V", false);
                        }
                    };
                }
            }, 0);
            return writer.toByteArray();
        }
    }
}
