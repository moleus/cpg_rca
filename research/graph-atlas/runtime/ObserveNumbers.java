import java.nio.file.*;
import jdk.internal.org.objectweb.asm.*;

class ObserveNumbers implements Opcodes {
    public static void main(String[] args) throws Exception {
        Path path = Path.of(args[0]);
        ClassReader reader = new ClassReader(Files.readAllBytes(path));
        ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8, writer) {
            public MethodVisitor visitMethod(int flags, String name, String desc, String sig, String[] errors) {
                var out = super.visitMethod(flags, name, desc, sig, errors);
                return new MethodVisitor(ASM8, out) {
                    int line;
                    public void visitLineNumber(int value, Label at) {
                        line = value;
                        super.visitLineNumber(value, at);
                    }
                    void record(String op, String id) {
                        super.visitInsn(DUP);
                        super.visitLdcInsn(name + ":" + line + " " + op + " " + id);
                        super.visitMethodInsn(INVOKESTATIC, "Numbers", "record", "(ILjava/lang/String;)V", false);
                    }
                    public void visitVarInsn(int op, int slot) {
                        if (op == ISTORE) record("store", "slot" + slot);
                        super.visitVarInsn(op, slot);
                        if (op == ILOAD) record("load", "slot" + slot);
                    }
                    public void visitFieldInsn(int op, String owner, String field, String type) {
                        boolean watch = owner.equals(reader.getClassName()) && type.equals("I");
                        if (watch && op == PUTSTATIC) record("putstatic", field);
                        if (watch && op == PUTFIELD) record("putfield", field);
                        super.visitFieldInsn(op, owner, field, type);
                        if (watch && op == GETSTATIC) record("getstatic", field);
                        if (watch && op == GETFIELD) record("getfield", field);
                    }
                    public void visitInsn(int op) {
                        super.visitInsn(op);
                        if (op == IADD) record("sum", "int");
                    }
                };
            }
        }, 0);
        Files.write(path, writer.toByteArray());
    }
}
