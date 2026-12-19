/* Compile-time cross-check. Source files are held in memory and never run. */
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.lang.model.element.*;
import javax.tools.*;
import com.sun.source.tree.*;
import com.sun.source.util.*;

class Inspect {
    static class Unit extends SimpleJavaFileObject {
        final String text;
        final int index;
        final int[] bytes;
        Unit(int id, String name, byte[] input) {
            super(URI.create("mem:///" + id + "/" + name), Kind.SOURCE);
            index = id;
            text = new String(input, StandardCharsets.UTF_8);
            if (!Arrays.equals(input, text.getBytes(StandardCharsets.UTF_8)))
                throw new IllegalArgumentException("Expected UTF-8");
            bytes = new int[text.length()+1];
            for (int i=0; i<text.length();) {
                int cp=text.codePointAt(i), next=i+Character.charCount(cp);
                bytes[next]=bytes[i]+(cp<=127?1:cp<=2047?2:cp<=65535?3:4);
                i=next;
            }
        }
        public CharSequence getCharContent(boolean ignore) {return text;}
    }
    public static void main(String[] args) throws Exception {
        var compiler=ToolProvider.getSystemJavaCompiler();
        var input=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8));
        var units=new LinkedHashMap<URI,Unit>();
        for (String line; (line=input.readLine())!=null;) {
            var fields=line.split("\t",3);
            var u=new Unit(Integer.parseInt(fields[0]),fields[1],Base64.getDecoder().decode(fields[2]));
            units.put(u.toUri(),u);
        }
        var diagnostics=new DiagnosticCollector<JavaFileObject>();
        var opts=List.of("-proc:none","-implicit:none","-Xmaxerrs","100000","-classpath","/dev/null/empty","-sourcepath","/dev/null/empty");
        JavacTask task=(JavacTask)compiler.getTask(null,null,diagnostics,opts,null,units.values());
        var parsed=new ArrayList<CompilationUnitTree>();
        task.parse().forEach(parsed::add);
        var trees=Trees.instance(task);
        var spots=trees.getSourcePositions();
        var calls=new ArrayList<TreePath>();
        for (var doc:parsed) {
            new TreePathScanner<Void,Void>() {
                void save() { calls.add(getCurrentPath()); }
                public Void visitMethodInvocation(MethodInvocationTree n,Void p) {
                    save();return super.visitMethodInvocation(n,p);
                }
                public Void visitNewClass(NewClassTree n,Void p) {
                    save();return super.visitNewClass(n,p);
                }
                public Void visitMemberReference(MemberReferenceTree n,Void p) {
                    save();return super.visitMemberReference(n,p);
                }
            }.scan(doc,null);
        }
        task.analyze();
        var errors=new HashMap<URI,List<Long>>();
        for (var d:diagnostics.getDiagnostics())
            if (d.getKind()==Diagnostic.Kind.ERROR && d.getSource()!=null)
                errors.computeIfAbsent(d.getSource().toUri(),k->new ArrayList<>()).add(d.getPosition());
        for (var path:calls) {
            var doc=path.getCompilationUnit();
            var u=units.get(doc.getSourceFile().toUri());
            var leaf=path.getLeaf();
            int lo=(int)spots.getStartPosition(doc,leaf),hi=(int)spots.getEndPosition(doc,leaf);
            if (lo<0 || hi<lo) continue;
            boolean inside=false;
            for (var p=path.getParentPath();p!=null;p=p.getParentPath())
                if (p.getLeaf().getKind()==Tree.Kind.METHOD) {inside=true;break;}
            int kind=0,arity=0;
            if (leaf instanceof MethodInvocationTree c) {
                String expr=c.getMethodSelect().toString();
                if (expr.equals("super") || expr.equals("this") || expr.endsWith(".super"))kind=2;
                arity=c.getArguments().size();
            } else if (leaf instanceof NewClassTree c) {
                kind=1;arity=c.getArguments().size();
            } else kind=3;
            boolean noisy=errors.getOrDefault(u.toUri(),List.of()).stream().anyMatch(x->lo<=x && x<hi);
            int target=-1,offset=-1,external=0;
            if (trees.getElement(path) instanceof ExecutableElement method) {
                var tp=trees.getPath(method);
                if (tp!=null) {
                    var td=tp.getCompilationUnit();
                    var unit=units.get(td.getSourceFile().toUri());
                    int b=(int)spots.getStartPosition(td,tp.getLeaf());
                    if (unit!=null && b>=0 && spots.getEndPosition(td,tp.getLeaf())>b) {
                        target=unit.index;
                        offset=unit.bytes[b];
                    }
                } else {
                    var module=task.getElements().getModuleOf(method);
                    if (module!=null && module.getQualifiedName().toString().startsWith("java.")) external=1;
                }
            }
            System.out.println(u.index+" "+u.bytes[lo]+" "+kind+" "+arity+" "+(inside?1:0)+" "+(noisy?1:0)+" "+target+" "+offset+" "+external);
        }
    }
}
