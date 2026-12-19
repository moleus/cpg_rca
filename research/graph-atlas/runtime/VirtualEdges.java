import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import javax.tools.*;
import java.util.*;
import java.io.*;
import java.nio.file.*;

public final class VirtualEdges extends TreePathScanner<Void,Void> {
    final Trees trees;
    final Types types;
    final Elements elements;
    final Path dir;
    final PrintWriter out;
    record Declaration(ExecutableElement method,String pos) {}
    record Site(ExecutableElement target,String pos,TypeMirror receiver) {}
    final Map<String,List<Declaration>> bodies=new HashMap<>();
    final List<Site> sites=new ArrayList<>();

    VirtualEdges(Path dir,JavacTask task,PrintWriter out) {
        this.dir=dir;
        this.out=out;
        trees=Trees.instance(task);
        elements=task.getElements();
        types=task.getTypes();
    }

    String pos(Tree t) {
        var u=getCurrentPath().getCompilationUnit();
        long p=trees.getSourcePositions().getStartPosition(u,t);
        return dir.relativize(Path.of(u.getSourceFile().toUri()))+"\t"+
            (p<0?0:u.getLineMap().getLineNumber(p))+"\t"+(p<0?0:u.getLineMap().getColumnNumber(p));
    }

    String name(ExecutableElement f) {
        return f.getSimpleName()+"/"+f.getParameters().size();
    }

    public Void visitMethod(MethodTree t,Void v) {
        if (t.getBody()!=null && trees.getElement(getCurrentPath()) instanceof ExecutableElement f
                && f.getKind()==ElementKind.METHOD && !f.getModifiers().contains(Modifier.STATIC)
                && !f.getModifiers().contains(Modifier.PRIVATE))
            bodies.computeIfAbsent(name(f),k->new ArrayList<>()).add(new Declaration(f,pos(t)));
        return super.visitMethod(t,v);
    }

    boolean subtype(TypeMirror type,String owner) {
        return type!=null && type.getKind()==TypeKind.DECLARED &&
            types.isSubtype(types.erasure(type),types.erasure(elements.getTypeElement(owner).asType()));
    }

    public Void visitMethodInvocation(MethodInvocationTree t,Void v) {
        if (trees.getElement(getCurrentPath()) instanceof ExecutableElement f &&
                !f.getModifiers().contains(Modifier.STATIC) && f.getKind()==ElementKind.METHOD) {
            TypeMirror receiver=null;
            if (t.getMethodSelect() instanceof MemberSelectTree m) {
                var select=new TreePath(getCurrentPath(),m);
                receiver=trees.getTypeMirror(new TreePath(select,m.getExpression()));
            }
            if (f.getModifiers().contains(Modifier.ABSTRACT) && f.getReturnType().getKind()!=TypeKind.VOID)
                sites.add(new Site(f,pos(t),receiver));
            String n=name(f);
            if ((n.equals("put/2") && subtype(receiver,"java.util.Map")) ||
                (n.equals("add/1") && subtype(receiver,"java.util.Collection")) ||
                (n.equals("set/2") && subtype(receiver,"java.util.List")))
                out.println("container\t"+pos(t)+"\t"+f.getSimpleName());
        }
        return super.visitMethodInvocation(t,v);
    }

    void link() {
        for (var site:sites) {
            var parent=site.target();
            for (var body:bodies.getOrDefault(name(parent),List.of())) {
                var child=body.method();
                var owner=(TypeElement)child.getEnclosingElement();
                if (site.receiver()!=null && site.receiver().getKind()==TypeKind.DECLARED &&
                        !types.isSubtype(types.erasure(owner.asType()),types.erasure(site.receiver()))) continue;
                if (elements.overrides(child,parent,owner))
                    out.println("dispatch\t"+site.pos()+"\t"+parent.getSimpleName()+"\t"+body.pos());
            }
        }
    }

    static void run(Path dir) throws Exception {
        dir=dir.toAbsolutePath().normalize();
        var compiler=ToolProvider.getSystemJavaCompiler();
        try (var files=compiler.getStandardFileManager(null,Locale.ROOT,java.nio.charset.StandardCharsets.UTF_8);
             var pw=new PrintWriter(Files.newBufferedWriter(dir.resolve("virtual.tsv")))) {
            var src=files.getJavaFileObjectsFromPaths(Files.readAllLines(dir.resolve("paths")).stream()
                .map(dir::resolve).toList());
            int[] errors={0};
            var task=(JavacTask)compiler.getTask(null,files,
                d->{if (d.getKind()==Diagnostic.Kind.ERROR) errors[0]++;},
                List.of("-proc:none","-classpath",dir.resolve("empty").toString(),"-Xmaxerrs","100000"),null,src);
            var units=task.parse();
            task.analyze();
            var g=new VirtualEdges(dir,task,pw);
            for (var u:units) g.scan(u,null);
            g.link();
            pw.println("D\t"+errors[0]);
            if (pw.checkError()) throw new IOException("incomplete virtual edges");
        }
    }

    public static void main(String[] args) throws Exception {
        for (String arg:args) run(Path.of(arg));
    }
}
