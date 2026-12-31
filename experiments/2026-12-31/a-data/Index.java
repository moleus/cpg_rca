import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.tools.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.io.*;

/** Emits TSV declarations and resolved calls from one upstream production tree at a time. */
public class Index {
  static void extract(Path root, Path out) throws Exception {
    long start = System.nanoTime();
    Files.createDirectories(out);
    JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
    DiagnosticCollector<JavaFileObject> logs = new DiagnosticCollector<>();
    try (var manager = compiler.getStandardFileManager(logs, Locale.ROOT, StandardCharsets.UTF_8);
         var files = Files.walk(root);
         var methods = Files.newBufferedWriter(out.resolve("methods.tsv"));
         var calls = Files.newBufferedWriter(out.resolve("calls.tsv"))) {
      var units = manager.getJavaFileObjectsFromPaths(files.filter(p -> p.toString().endsWith(".java")).sorted().toList());
      var task = (JavacTask) compiler.getTask(null, manager, logs,
          List.of("-source","8","-proc:none","-classpath",out.toString()), null, units);
      var trees = Trees.instance(task);
      var ast = task.parse();
      task.analyze();
      var pos = trees.getSourcePositions();
      for (CompilationUnitTree cu : ast) {
        String path = root.relativize(Path.of(cu.getSourceFile().toUri())).toString();
        new TreePathScanner<Void,String>() {
          String owner(ExecutableElement e) {
            return task.getElements().getBinaryName((TypeElement)e.getEnclosingElement()).toString();
          }
          String id(ExecutableElement e) {
            return owner(e)+"#"+e.toString().replaceAll("\\s+", " ");
          }
          void emit(Writer writer, Object... fields) {
            try {
              var parts = new StringJoiner("\t");
              for (Object v: fields) parts.add(v.toString());
              writer.write(parts+"\n");
            } catch (IOException e) { throw new UncheckedIOException(e); }
          }
          @Override public Void visitClass(ClassTree t,String caller) {
            return super.visitClass(t,null);
          }
          @Override public Void visitMethod(MethodTree t,String prior) {
            long l=pos.getStartPosition(cu,t), r=pos.getEndPosition(cu,t);
            if (t.getBody()==null || l<0 || r<=l) return null; // skip compiler-generated constructors
            var method=(ExecutableElement)trees.getElement(getCurrentPath());
            emit(methods,path,cu.getLineMap().getLineNumber(l),cu.getLineMap().getLineNumber(r-1),
                 owner(method),method.getSimpleName(),id(method));
            return super.visitMethod(t,id(method));
          }
          void edge(String caller) {
            if (caller!=null && trees.getElement(getCurrentPath()) instanceof ExecutableElement target)
              emit(calls,caller,id(target));
          }
          @Override public Void visitMethodInvocation(MethodInvocationTree t,String caller) {
            edge(caller);
            return super.visitMethodInvocation(t,caller);
          }
          @Override public Void visitNewClass(NewClassTree t,String caller) {
            edge(caller);
            return super.visitNewClass(t,caller);
          }
        }.scan(cu,null);
      }
    }
    List<String> errors = logs.getDiagnostics().stream().filter(d -> d.getKind()==Diagnostic.Kind.ERROR)
        .map(d -> d.getMessage(Locale.ROOT)).toList();
    Files.write(out.resolve("errors.txt"),errors);
    System.out.println(root+"\t"+errors.size()+"\t"+(System.nanoTime()-start)/1e9);
  }
  public static void main(String[] args) throws Exception {
    for (int i=1;i<=10;i++) extract(Path.of("buggy/"+i+"/main").toAbsolutePath(),
                                  Path.of("build/index/"+i).toAbsolutePath());
  }
}
