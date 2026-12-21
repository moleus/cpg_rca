import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;
import javax.tools.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

final class CollectionOrigins extends TreePathScanner<Void,Integer> {
    record Site(int method, int line, String getter, ExecutableElement declaration, String action) {}
    final Whole graph;
    final Set<Integer> roots;
    final Map<String,List<Site>> writes=new TreeMap<>();
    final List<Site> reads=new ArrayList<>();
    final Map<String,Integer> counts=new TreeMap<>();
    final Map<ExecutableElement,Integer> ids=new HashMap<>();

    CollectionOrigins(Whole graph, Set<Integer> roots) {
        this.graph=graph;
        this.roots=roots;
    }
    void count(String key) {counts.merge(key,1,Integer::sum);}
    boolean production(int id) {return id>0 && graph.methods.get(id).production;}
    static String name(MethodInvocationTree m) {
        return switch (m.getMethodSelect().getKind()) {
            case IDENTIFIER -> ((IdentifierTree)m.getMethodSelect()).getName().toString();
            case MEMBER_SELECT -> ((MemberSelectTree)m.getMethodSelect()).getIdentifier().toString();
            default -> "";
        };
    }
    @Override public Void visitClass(ClassTree t,Integer ignored) {
        return super.visitClass(t,0);
    }
    @Override public Void visitMethod(MethodTree t,Integer ignored) {
        int id=graph.methodIds.getOrDefault(t,0);
        if(id>0 && graph.trees.getElement(getCurrentPath()) instanceof ExecutableElement e)
            ids.put(e,id);
        return super.visitMethod(t,id);
    }
    void capture(TreePath path,int id,String action,boolean write) {
        while(path.getLeaf() instanceof ParenthesizedTree group)
            path=new TreePath(path,group.getExpression());
        if(!(path.getLeaf() instanceof MethodInvocationTree getter) || !getter.getArguments().isEmpty()) return;
        String key=name(getter);
        if(!key.startsWith("get") || key.length()<=3 || !Character.isUpperCase(key.codePointAt(3))) return;
        var target=graph.trees.getElement(path);
        ExecutableElement decl=target instanceof ExecutableElement e &&
            e.getKind()==ElementKind.METHOD && e.getReturnType().getKind()!=TypeKind.ERROR &&
            e.getParameters().isEmpty()?e:null;
        String kind=write?"writer":"reader";
        count(kind);
        if(decl==null) count(kind+"Unresolved");
        Site site=new Site(id,graph.line(path.getCompilationUnit(),getter),key,decl,action);
        if(write) writes.computeIfAbsent(key,k->new ArrayList<>()).add(site);
        else reads.add(site);
    }
    @Override public Void visitEnhancedForLoop(EnhancedForLoopTree t,Integer id) {
        if(roots.contains(id)) capture(new TreePath(getCurrentPath(),t.getExpression()),id,"each",false);
        return super.visitEnhancedForLoop(t,id);
    }
    @Override public Void visitMethodInvocation(MethodInvocationTree t,Integer id) {
        if(id>0 && t.getMethodSelect() instanceof MemberSelectTree m) {
            String op=name(t);
            int n=t.getArguments().size();
            boolean write=switch(op) {
                case "add","addAll" -> n==1 || n==2;
                case "put","putIfAbsent","set" -> n==2;
                case "putAll","offer","push" -> n==1;
                default -> false;
            };
            boolean read=switch(op) {
                case "get","contains","containsKey","containsValue","forEach" -> n==1;
                case "getOrDefault" -> n==2;
                case "isEmpty","size","iterator","stream","entrySet","keySet","values","peek" -> n==0;
                default -> false;
            };
            if((write && production(id)) || (read && roots.contains(id))) {
                var select=new TreePath(getCurrentPath(),m);
                capture(new TreePath(select,m.getExpression()),id,op,write);
            }
        }
        return super.visitMethodInvocation(t,id);
    }
    void emit(PrintStream out) {
        for(Site r:reads) {
            for(Site w:writes.getOrDefault(r.getter(),List.of())) {
                if(roots.contains(w.method())) continue;
                int reader=ids.getOrDefault(r.declaration(),0);
                int writer=ids.getOrDefault(w.declaration(),0);
                String kind;
                if(r.declaration()==null || w.declaration()==null) kind="unknown";
                else if(!r.declaration().equals(w.declaration())) kind="different";
                else kind=reader>0?"same":"external";
                count(kind);
                out.printf(Locale.ROOT,"W\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s%n",
                    kind,r.method(),w.method(),r.line(),w.line(),reader,writer,r.action(),w.action());
            }
        }
        for(var e:counts.entrySet()) out.println("C\t"+e.getKey()+"\t"+e.getValue());
    }
    public static void main(String[] args) throws Exception {
        var in=new DataInputStream(new BufferedInputStream(System.in,1<<20));
        var roots=new TreeSet<Integer>();
        int nr=in.readInt();
        if(nr<0) throw new IOException("invalid count");
        for(int i=0;i<nr;i++) if(!roots.add(in.readInt())) throw new IOException("duplicate root");
        List<JavaFileObject> sources=new ArrayList<>(), modules=new ArrayList<>();
        Map<String,Whole.Source> all=new TreeMap<>();
        int n=in.readInt();
        if(n<1) throw new IOException("empty inventory");
        for(int i=0;i<n;i++) {
            String name=Whole.text(in);
            int flag=in.readInt();
            if(flag!=0 && flag!=1) throw new IOException("invalid flag");
            var file=new Whole.Source(name,flag,Whole.bytes(in));
            if(all.put(name,file)!=null) throw new IOException("duplicate path");
            (name.equals("module-info.java") || name.endsWith("/module-info.java")?modules:sources).add(file);
        }
        if(in.read()!=-1) throw new IOException("trailing bytes");
        var compiler=ToolProvider.getSystemJavaCompiler();
        var errors=new Whole.Errors();
        var opts=List.of("-proc:none","-implicit:none","-classpath","/nonexistent-whole-graph-empty",
                          "-sourcepath","/nonexistent-whole-graph-empty","-Xmaxerrs","1000000");
        try(var manager=compiler.getStandardFileManager(null,Locale.ROOT,StandardCharsets.UTF_8)) {
            var task=(JavacTask)compiler.getTask(null,manager,errors,opts,null,sources);
            var graph=new Whole(Trees.instance(task),new Whole.Seeds(List.of(),List.of(),Set.of()),System.out,false);
            List<CompilationUnitTree> units=new ArrayList<>();
            for(var u:task.parse()) {
                units.add(u);
                graph.inventory(u,all.get(u.getSourceFile().getName()).flags==1);
            }
            if(!modules.isEmpty()) {
                var aux=(JavacTask)compiler.getTask(null,manager,errors,opts,null,modules);
                for(var u:aux.parse()) if(!graph.parsed.add(u.getSourceFile().getName()))
                    throw new IOException("repeated module");
            }
            if(!graph.parsed.equals(all.keySet())) throw new IOException("partial inventory");
            for(int id:roots) if(id<=0 || id>=graph.methods.size()) throw new IOException("invalid root");
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            for(Whole.Method m:graph.methods) if(m!=null)
                digest.update((m.id+"\t"+m.key+"\n").getBytes(StandardCharsets.UTF_8));
            errors.parsed=true;
            task.analyze();
            var scan=new CollectionOrigins(graph,roots);
            for(var u:units) scan.scan(u,0);
            scan.emit(System.out);
            System.out.printf(Locale.ROOT,"D\t%d\t%d\t%d\t%d\t%d\t%s%n",all.size(),
                graph.methods.size()-1,roots.size(),errors.syntax,errors.attribution,
                HexFormat.of().formatHex(digest.digest()));
            if(System.out.checkError()) throw new IOException("output failed");
        }
    }
}
