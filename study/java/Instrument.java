import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Copies a class directory and puts Fault.point(id) before actions that may throw. usage: <in> <out> <points.tsv> */
public class Instrument {
    public static void main(String[] args) throws IOException {
        Path in = Paths.get(args[0]), out = Paths.get(args[1]);
        int id = 0;
        try (PrintWriter points = new PrintWriter(args[2]); Stream<Path> files = Files.walk(in)) {
            for (Path p : files.filter(Files::isRegularFile).sorted().collect(Collectors.toList())) {
                Path target = out.resolve(in.relativize(p));
                Files.createDirectories(target.getParent());
                if (!p.toString().endsWith(".class") || p.getFileName().toString().startsWith("Driver")) {
                    Files.copy(p, target, StandardCopyOption.REPLACE_EXISTING);
                    continue;
                }
                ClassNode c = new ClassNode();
                new ClassReader(Files.readAllBytes(p)).accept(c, 0);
                for (MethodNode m : c.methods) {
                    if (m.name.equals("<clinit>") || m.name.equals("<init>") && args.length > 3) continue;
                    int line = 0;
                    for (AbstractInsnNode a : m.instructions.toArray()) {
                        if (a instanceof LineNumberNode) line = ((LineNumberNode) a).line;
                        int o = a.getOpcode();
                        boolean call = a instanceof MethodInsnNode && !((MethodInsnNode) a).owner.startsWith("org/slf4j/");
                        boolean other = o == Opcodes.IDIV || o == Opcodes.IREM || (o >= Opcodes.IALOAD && o <= Opcodes.SALOAD)
                                || o == Opcodes.GETFIELD;
                        if (!call && !other) continue;
                        InsnList add = new InsnList();
                        add.add(new LdcInsnNode(id));
                        add.add(new MethodInsnNode(Opcodes.INVOKESTATIC, "lsa/Fault", "point", "(I)V", false));
                        m.instructions.insertBefore(a, add);
                        points.println(id + "\t" + c.name + "." + m.name + "\t" + line);
                        id++;
                    }
                }
                ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
                c.accept(w);
                Files.write(target, w.toByteArray());
            }
        }
    }
}
