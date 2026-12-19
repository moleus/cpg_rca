import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.tree.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Offline probes on newly compiled copies of four allowlisted, isolated methods. */
public final class Observe {
    static String revision, cls, method;
    static int line;

    static InsnList tap(String name, String descriptor, AbstractInsnNode... arguments) {
        InsnList call = new InsnList();
        for (AbstractInsnNode n : arguments) call.add(n);
        call.add(new LdcInsnNode(line));
        call.add(new MethodInsnNode(INVOKESTATIC, "probe/Tap", name, descriptor, false));
        if (!name.equals("cover")) {
            String item = name.equals("classification")
                    ? (((LdcInsnNode) arguments[0]).cst.equals(1) ? "lowercase" : "digit") : name;
            System.out.printf("%s,%s,%s,%d,%s%n", revision, cls,
                    name.equals("enter") ? ((LdcInsnNode) arguments[0]).cst
                            : method + (name.equals("bulk") ? "_bulk" : ""), line, item);
        }
        return call;
    }

    static void instrument(String pkg, String type, String target, String desc) throws Exception {
        revision = pkg.equals("oldtap") ? "parent" : "fix";
        cls = type;
        method = target;
        Path file = Path.of(pkg, cls + ".class");
        ClassReader original = new ClassReader(Files.readAllBytes(file));
        ClassNode cn = new ClassNode();
        original.accept(cn, 0);
        List<MethodNode> found = cn.methods.stream()
                .filter(m -> m.name.equals(target) && (desc.isEmpty() || m.desc.equals(desc))).toList();
        if (found.size() != 1) throw new AssertionError(type);
        MethodNode m = found.get(0);
        InsnList code = m.instructions;
        int counter = -1;
        if (method.equals("getMinimumMidpointArray")) {
            LocalVariableNode var = m.localVariables.stream()
                    .filter(v -> v.name.equals("diffIdx")).findFirst().orElseThrow();
            if (!var.desc.equals(pkg.equals("oldtap") ? "S" : "I")) throw new AssertionError();
            counter = var.index;
        }
        boolean first = true;
        boolean bulk = desc.equals("([BII)I");
        boolean focused = !bulk && (method.equals("read") || method.equals("isSupportedCharacter")
                || method.equals("getMinimumMidpointArray") || method.equals("findIndex"));
        line = -1;
        boolean mark = false;
        for (AbstractInsnNode n : code.toArray()) {
            if (n instanceof LineNumberNode ln) {
                line = ln.line;
                mark = true;
            }
            if (n.getOpcode() < 0) continue;
            if (first) {
                String label = bulk ? "read_bulk" : method;
                code.insertBefore(n, tap("enter", "(Ljava/lang/String;I)V", new LdcInsnNode(label)));
                first = false;
            }
            if (bulk && n.getOpcode() == IRETURN) code.insertBefore(n, tap("bulk", "(II)I"));
            if (!focused) continue;
            if (mark) {
                code.insertBefore(n, tap("cover", "(I)V"));
                mark = false;
            }
            // In the parent the increment is narrowed to short before ISTORE.
            // In the fixed code it is a single IINC. Read either form after arithmetic.
            if (n instanceof VarInsnNode v && v.getOpcode() == ISTORE
                    && v.var == counter && line == 437) {
                code.insertBefore(n, tap("counter", "(II)I"));
            } else if (n instanceof IincInsnNode inc && inc.var == counter) {
                InsnList hook = tap("counter", "(II)I", new VarInsnNode(ILOAD, counter));
                hook.add(new VarInsnNode(ISTORE, counter));
                code.insert(n, hook);
            } else if (n instanceof MethodInsnNode c) {
                switch (c.owner + "." + c.name + c.desc) {
                    case "java/nio/ByteBuffer.hasRemaining()Z" ->
                        code.insert(n, tap("remaining", "(ZI)Z"));
                    case "java/nio/ByteBuffer.get()B" ->
                        code.insert(n, tap("consumed", "(II)I"));
                    case "java/lang/Character.isLowerCase(C)Z", "java/lang/Character.isDigit(C)Z" ->
                        code.insert(n, tap("classification", "(ZII)Z",
                                new LdcInsnNode(c.name.equals("isLowerCase") ? 1 : 2)));
                    case "java/util/Random.nextInt()I", "java/util/Random.nextInt(I)I" ->
                        code.insert(n, tap("draw", "(III)I",
                                new LdcInsnNode(c.desc.equals("(I)I") ? 1 : 0)));
                    default -> { }
                }
            } else if (n.getOpcode() == IRETURN) {
                switch (method) {
                    case "read" -> code.insertBefore(n, tap("streamResult", "(II)I"));
                    case "isSupportedCharacter" ->
                        code.insertBefore(n, tap("supported", "(ZCI)Z", new VarInsnNode(ILOAD, 0)));
                    case "findIndex" ->
                        code.insertBefore(n, tap("index", "(III)I", new VarInsnNode(ILOAD, 3)));
                    default -> throw new AssertionError();
                }
            }
        }
        ClassWriter writer = new ClassWriter(original, ClassWriter.COMPUTE_MAXS);
        cn.accept(writer);
        Files.write(file, writer.toByteArray());
    }

    public static void main(String[] args) throws Exception {
        System.out.println("revision,class,method,line,probe");
        for (String pkg : List.of("oldtap", "newtap")) {
            instrument(pkg, "HFileWriterImpl", "getMidpoint", "");
            instrument(pkg, "IndexHelper", "defreezeBloomFilter", "");
            instrument(pkg, "BloomFilterSerializer", "deserialize", "");
            instrument(pkg, "ByteBufferUtil", "inputStream", "");
            instrument(pkg, "ByteBufferUtil$1", "read", "([BII)I");
            instrument(pkg, "HddsClientUtils", "verifyResourceName", "(Ljava/lang/String;Z)V");
            instrument(pkg, "HddsClientUtils", "doCharacterChecks", "");
            instrument(pkg, "CorrelationAttributePartitioner", "getPartition", "");
            instrument(pkg, "CorrelationAttributePartitioner", "hash", "");
            instrument(pkg, "HFileWriterImpl", "getMinimumMidpointArray", "([BII[BII)[B");
            instrument(pkg, "ByteBufferUtil$1", "read", "()I");
            instrument(pkg, "HddsClientUtils", "isSupportedCharacter", "(CZ)Z");
            instrument(pkg, "CorrelationAttributePartitioner", "findIndex", "(JI)I");
        }
    }
}
