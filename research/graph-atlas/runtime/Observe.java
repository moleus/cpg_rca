import java.io.*;
import java.nio.file.*;
import jdk.internal.org.objectweb.asm.*;

class ValueType {
    public static void record(Object value) {
        System.out.println("edge type " + (value == null ? "null" : value.getClass().getName()));
    }
}

class Observe implements Opcodes {
    public static void main(String[] args) throws IOException {
        for (var file : args) {
            var path = Path.of(file);
            var reader = new ClassReader(Files.readAllBytes(path));
            var writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
            reader.accept(new ClassVisitor(ASM8, writer) {
                public MethodVisitor visitMethod(int flags, String name, String desc, String sig, String[] errors) {
                    var original = super.visitMethod(flags, name, desc, sig, errors);
                    return new MethodVisitor(ASM8, original) {
                        int line;
                        public void visitLineNumber(int value, Label at) {
                            line = value;
                            super.visitLineNumber(value, at);
                        }
                        void event(String kind, String field) {
                            super.visitFieldInsn(GETSTATIC, "java/lang/System", "out", "Ljava/io/PrintStream;");
                            super.visitLdcInsn("edge " + reader.getClassName() + "." + name + ":" + line + " " + kind + " " + field);
                            super.visitMethodInsn(INVOKEVIRTUAL, "java/io/PrintStream", "println", "(Ljava/lang/String;)V", false);
                        }
                        public void visitFieldInsn(int op, String owner, String f, String type) {
                            if (op == PUTFIELD || op == GETFIELD) event(op == PUTFIELD ? "write" : "read", owner + "." + f);
                            super.visitFieldInsn(op, owner, f, type);
                        }
                        public void visitMethodInsn(int op, String owner, String method, String type, boolean itf) {
                            if (method.equals("put") && type.equals("(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;")) {
                                super.visitInsn(DUP);
                                super.visitMethodInsn(INVOKESTATIC, "ValueType", "record", "(Ljava/lang/Object;)V", false);
                            }
                            if (!method.startsWith("<")) event("call", owner + "." + method);
                            super.visitMethodInsn(op, owner, method, type, itf);
                        }
                    };
                }
            }, 0);
            Files.write(path, writer.toByteArray());
        }
    }
}
