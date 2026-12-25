"""Check prune.possible on the conformance cases: no method that ran may be removed.

Every program is compiled and run once with a recorder that notes every executed source line. The log is taken as complete in the strongest sense: every
method with a body that did not run is reported absent. More absent methods only remove more, so a method kept here is kept with every poorer true log.
The class Logger of the programs stands for a logging library: the graph takes its calls as log statements, so its own methods are left out.

usage: check_prune.py [case-name-prefix ...]
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
import prune
from flowgraph import FlowGraph
from javafacts import F_ABSTRACT, M_END, M_FLAGS, M_NAME, M_START
from snapshot import Snapshot

RECORDER = """
import java.util.*;

public class LineRecorder {
    static final Set<String> SEEN = Collections.synchronizedSet(new LinkedHashSet<>());

    public static void hit(String place) {
        SEEN.add(place);
    }
}
"""

HARNESS = r"""
import java.io.*;
import java.lang.reflect.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import javax.tools.*;
import jdk.internal.org.objectweb.asm.*;

public class Harness {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        StandardJavaFileManager files = compiler.getStandardFileManager(null, null, null);
        PrintStream real = System.out;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            Path dir = Path.of(line), out = dir.resolve("out");
            List<File> sources = new ArrayList<>();
            try (var walk = Files.walk(dir)) {
                walk.filter(p -> p.toString().endsWith(".java")).sorted().forEach(p -> sources.add(p.toFile()));
            }
            StringWriter errors = new StringWriter();
            if (!compiler.getTask(errors, files, null, List.of("--release", "21", "--enable-preview", "-g", "-d", out.toString(), "-proc:none"), null,
                    files.getJavaFileObjectsFromFiles(sources)).call()) {
                real.println("@@\t" + line + "\tCOMPILE " + errors.toString().replace("\n", " "));
                continue;
            }
            List<Path> classes;
            try (var walk = Files.walk(out)) {
                classes = walk.filter(p -> p.toString().endsWith(".class") && !p.endsWith("LineRecorder.class")).toList();
            }
            for (Path p : classes) {
                Files.write(p, instrument(Files.readAllBytes(p)));
            }
            String status = "OK";
            try (URLClassLoader loader = new URLClassLoader(new URL[] {out.toUri().toURL()}, ClassLoader.getPlatformClassLoader())) {
                System.setOut(new PrintStream(OutputStream.nullOutputStream()));
                Method main = loader.loadClass(Files.readString(dir.resolve("mainclass"))).getDeclaredMethod("main", String[].class);
                main.setAccessible(true);
                Throwable[] thrown = new Throwable[1];
                Thread thread = new Thread(() -> {
                    try {
                        main.invoke(null, (Object) new String[0]);
                    } catch (Throwable e) {
                        thrown[0] = e;
                    }
                });
                thread.setDaemon(true);
                thread.setContextClassLoader(loader);
                thread.start();
                thread.join(5000);
                System.setOut(real);
                status = thread.isAlive() ? "TIMEOUT" : thrown[0] != null ? "UNCAUGHT " + thrown[0].getCause() : "OK";
                Field seen = loader.loadClass("LineRecorder").getDeclaredField("SEEN");
                seen.setAccessible(true);
                for (Object place : new ArrayList<>((Collection<?>) seen.get(null))) {
                    real.println("##\t" + line + "\t" + place);
                }
            }
            real.println("@@\t" + line + "\t" + status);
        }
        System.exit(0);
    }

    static byte[] instrument(byte[] code) {
        ClassReader reader = new ClassReader(code);
        ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(Opcodes.ASM9, writer) {
            String file;

            public void visit(int version, int access, String name, String signature, String parent, String[] interfaces) {
                file = name.contains("/") ? name.substring(0, name.lastIndexOf('/') + 1) : "";
                super.visit(version, access, name, signature, parent, interfaces);
            }

            public void visitSource(String source, String debug) {
                file += source;
                super.visitSource(source, debug);
            }

            public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] exceptions) {
                MethodVisitor next = super.visitMethod(access, name, descriptor, signature, exceptions);
                if ((access & Opcodes.ACC_SYNTHETIC) != 0 && !name.startsWith("lambda$")) {
                    return next;
                }
                return new MethodVisitor(Opcodes.ASM9, next) {
                    int line = -1;

                    void note() {                      // a frame may stand between the line number and the instruction
                        if (line >= 0) {
                            super.visitLdcInsn(file + "\t" + name + "\t" + line);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC, "LineRecorder", "hit", "(Ljava/lang/String;)V", false);
                            line = -1;
                        }
                    }

                    public void visitLineNumber(int n, Label start) { super.visitLineNumber(n, start); line = n; }
                    public void visitInsn(int o) { note(); super.visitInsn(o); }
                    public void visitIntInsn(int o, int x) { note(); super.visitIntInsn(o, x); }
                    public void visitVarInsn(int o, int x) { note(); super.visitVarInsn(o, x); }
                    public void visitTypeInsn(int o, String t) { note(); super.visitTypeInsn(o, t); }
                    public void visitFieldInsn(int o, String a, String b, String c) { note(); super.visitFieldInsn(o, a, b, c); }
                    public void visitMethodInsn(int o, String a, String b, String c, boolean i) { note(); super.visitMethodInsn(o, a, b, c, i); }
                    public void visitInvokeDynamicInsn(String a, String b, Handle h, Object... x) { note(); super.visitInvokeDynamicInsn(a, b, h, x); }
                    public void visitJumpInsn(int o, Label l) { note(); super.visitJumpInsn(o, l); }
                    public void visitLdcInsn(Object x) { note(); super.visitLdcInsn(x); }
                    public void visitIincInsn(int a, int b) { note(); super.visitIincInsn(a, b); }
                    public void visitTableSwitchInsn(int a, int b, Label d, Label... l) { note(); super.visitTableSwitchInsn(a, b, d, l); }
                    public void visitLookupSwitchInsn(Label d, int[] k, Label[] l) { note(); super.visitLookupSwitchInsn(d, k, l); }
                    public void visitMultiANewArrayInsn(String d, int n) { note(); super.visitMultiANewArrayInsn(d, n); }
                };
            }
        }, 0);
        return writer.toByteArray();
    }
}
"""


def record(folders, work):
    """Executed (file, method name, line) of every program."""
    manifest = []
    for folder in folders:
        sources = {p.relative_to(folder).as_posix(): p.read_text() for p in sorted(folder.rglob("*.java"))}
        for name, text in sources.items():
            (work / folder.name / name).parent.mkdir(parents=True, exist_ok=True)
            (work / folder.name / name).write_text(text)
            if "static void main(" in text:
                package = re.search(r"^package\s+([\w.]+);", text, re.M)
                (work / folder.name / "mainclass").write_text((package.group(1) + "." if package else "") + Path(name).stem)
        (work / folder.name / "LineRecorder.java").write_text(RECORDER)
        manifest.append(str(work / folder.name))
    (work / "Harness.java").write_text(HARNESS)
    (work / "manifest").write_text("\n".join(manifest) + "\n")
    asm = ["--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"]
    subprocess.run(["javac", *asm, "-d", str(work), str(work / "Harness.java")], check=True, capture_output=True, timeout=110)
    done = subprocess.run(["java", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx256m", "--enable-preview", *asm, "-cp", str(work), "Harness",
                           str(work / "manifest")], capture_output=True, text=True, timeout=110)
    hits, status = {}, {}
    for row in done.stdout.splitlines():
        if row.startswith("##\t"):
            _, where, file, method, line = row.split("\t")
            hits.setdefault(Path(where).name, set()).add((file, method, int(line)))
        elif row.startswith("@@\t"):
            _, where, text = row.split("\t")
            status[Path(where).name] = text
    if done.returncode or len(status) != len(manifest):
        print(done.stderr[-3000:], file=sys.stderr)
    return hits, status


def executed(snap, hits):
    """The innermost method of the graph for every executed line. A lambda belongs to the method around it."""
    out = set()
    for file, name, line in hits:
        inside = [m for m in range(snap.n) if snap.path(m) == file and snap.m(m)[M_START] <= line <= snap.m(m)[M_END] and not snap.m(m)[M_FLAGS] & F_ABSTRACT
                  and (name.startswith("lambda$") or snap.m(m)[M_NAME] == name)]
        if inside:
            out.add(max(inside, key=lambda m: (snap.m(m)[M_START], -snap.m(m)[M_END])))
    return out


def lost(folder, hits):
    """(methods that ran, those of them that prune.possible removes)."""
    sources = {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*.java")) if p.relative_to(folder).parts[0] != "lib"}
    snap = Snapshot([(p, javafacts.parse(s)) for p, s in sources.items()])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(s) for s in sources.values()])
    ran = executed(snap, hits)
    roots = [m for m in range(snap.n) if snap.m(m)[M_NAME] == "main" and "[" in "".join(snap.m(m)[2])]
    kept = prune.possible(graph, roots, {m for m in range(snap.n) if not snap.m(m)[M_FLAGS] & F_ABSTRACT} - ran)
    ran = {m for m in ran if snap.type_facts(snap.m_type[m])[0] != "Logger"}
    label = lambda m: f"{snap.type_facts(snap.m_type[m])[0]}.{snap.m(m)[M_NAME]}:{snap.m(m)[M_START]}"
    return ran, sorted(label(m) for m in ran - kept)


def main():
    folders = [p for p in sorted((HERE / "cases").iterdir()) if p.is_dir() and (len(sys.argv) < 2 or any(p.name.startswith(x) for x in sys.argv[1:]))]
    total, removed, bad = 0, 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(0, len(folders), 60):
            work = Path(tmp) / str(k)
            work.mkdir()
            hits, status = record(folders[k:k + 60], work)
            for folder in folders[k:k + 60]:
                if status.get(folder.name) != "OK":
                    bad += 1
                    print(f"{folder.name:45s} NOT CHECKED: {status.get(folder.name)}")
                    continue
                ran, gone = lost(folder, hits.get(folder.name, ()))
                total, removed = total + len(ran), removed + len(gone)
                if gone:
                    print(f"{folder.name:45s} ran {len(ran)}, removed {gone}")
    print(f"programs {len(folders)}, not checked {bad}; methods that ran {total}, removed by mistake {removed}")
    return bool(removed or bad)


if __name__ == "__main__":
    sys.exit(main())
