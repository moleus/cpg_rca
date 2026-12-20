import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.tools.*;
import java.util.*;
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.function.Predicate;

/** Full-file javac pass over verified in-memory sources. No bytecode or processors. */
public final class Whole extends VariableGraph {
    static final int CAP = 24;
    static final String[] MODES = {"values","receiver","wide","log","exact","calls","backcall","bothcall"};
    static final class Source extends SimpleJavaFileObject {
        final String path;
        final int flags;
        final byte[] raw;
        Source(String path, int flags, byte[] raw) throws Exception {
            super(new URI("mem", null, "/" + path, null), Kind.SOURCE);
            this.path = path;
            this.flags = flags;
            this.raw = raw;
        }
        public String getName() {return path;}
        public CharSequence getCharContent(boolean ignore) {
            return new String(raw, StandardCharsets.UTF_8);
        }
    }
    record Key(String path, int lo, int hi, String name) {
        static Key parse(String key) {
            int c = key.lastIndexOf(':'), dash = key.indexOf('-',c), space = key.indexOf(' ',dash);
            return new Key(key.substring(0,c), Integer.parseInt(key.substring(c+1,dash)),
                    Integer.parseInt(key.substring(dash+1,space)), key.substring(space+1));
        }
        boolean contains(String path, int start, String method, int line) {
            return this.path.equals(path) && lo <= start && start <= line && line <= hi
                && (name.equals(method) || method.equals("<init>") && !name.isEmpty() && Character.isUpperCase(name.charAt(0)));
        }
        public String toString() { return path + ":" + lo + "-" + hi + " " + name; }
    }
    record Seeds(List<Key> logs, List<Key> frames, Set<String> lines) {}
    static final Set<String> LOG = Set.of("info","warn","error","fatal","trace","debug","log","warning");
    static final boolean LOG_INFO = Boolean.getBoolean("whole.logInfo");
    static final Set<String> EXPR = Set.of("read","write","op","literal","local","call");
    static final Set<String> OBS = Set.of("call","read","write","throw","guard","op");
    static final class Method {
        final int id;
        final Key key;
        final boolean production;
        int nodes, expr, calls, sourceCalls, externalCalls, uncertainCalls, role;
        final int[] best = new int[MODES.length];
        final int[] witness = new int[MODES.length];
        Method(int id, Key key, boolean prod) {
            this.id=id; this.key=key; production=prod;
            Arrays.fill(best, -1);
        }
    }
    record Node(String path, int line, int owner, String op, String name, int decl) {}
    // Reverse adjacency in primitive arrays, avoiding materialising a graph TSV.
    static final class Edges {
        int count;
        int[] head=new int[1024], to=new int[1024], link=new int[1024];
        String[] rel=new String[1024];
        void add(int from,int dest,String type) {
            if (from>=head.length) head=Arrays.copyOf(head,Math.max(head.length*2,from+1));
            if (++count==to.length) {
                to=Arrays.copyOf(to,count*2);
                link=Arrays.copyOf(link,count*2);
                rel=Arrays.copyOf(rel,count*2);
            }
            to[count]=dest; link[count]=head[from]; rel[count]=type; head[from]=count;
        }
        int first(int i) {return i<head.length?head[i]:0;}
    }
    final Map<String,Long> totals = new TreeMap<>();
    final Map<String,Boolean> production=new HashMap<>();
    final List<Node> nodes=new ArrayList<>();
    final List<Method> methods=new ArrayList<>();
    final Set<Tree> explicitCalls=Collections.newSetFromMap(new IdentityHashMap<>());
    final Map<MethodTree,Integer> methodIds=new IdentityHashMap<>();
    final Map<Element,Integer> methodElements=new IdentityHashMap<>();
    final Map<String,List<Key>> logKeys=new HashMap<>(), stackKeys=new HashMap<>();
    final Set<Key> logMapped=new HashSet<>(), stackMapped=new HashSet<>();
    final Set<String> observed;
    final Edges rev=new Edges(), forward=new Edges(), callers=new Edges();
    final List<Integer> logRoots=new ArrayList<>(), frameRoots=new ArrayList<>(),
        broadRoots=new ArrayList<>(), exactRoots=new ArrayList<>(), active=new ArrayList<>();
    final MessageDigest digest;
    final boolean dump;
    final Detail detail;
    final Extra extra;
    final long randomSeed;
    final PrintStream outStream;
    int current;
    final Set<String> parsed=new TreeSet<>();
    final Map<String,int[]> inventory = new TreeMap<>();
    Whole(Trees trees, Seeds s, PrintStream outStream, boolean dump) throws Exception {
        super(trees,null);
        nodes.add(null); methods.add(null);
        this.outStream=outStream; this.dump=dump;
        detail=Boolean.getBoolean("whole.detail")?new Detail(this):null;
        randomSeed=7919L*s.logs().hashCode()+104729L*s.frames().hashCode()+15311L;
        extra=Boolean.getBoolean("whole.extra")?new Extra(this,s):null;
        digest=MessageDigest.getInstance("SHA-256");
        for (Key k:s.logs) logKeys.computeIfAbsent(k.path,a->new ArrayList<>()).add(k);
        for (Key k:s.frames) stackKeys.computeIfAbsent(k.path,a->new ArrayList<>()).add(k);
        observed=s.lines;
    }
    void count(String key) {totals.merge(key,1L,Long::sum);}
    void emit(String line) {
        digest.update((line+"\n").getBytes(StandardCharsets.UTF_8));
        if (dump) outStream.println(line);
    }
    void inventory(CompilationUnitTree u, boolean prod) {
        String path=u.getSourceFile().getName();
        if (!parsed.add(path)) throw new IllegalStateException("duplicate source "+path);
        production.put(path,prod);
        int[] row=new int[4];
        inventory.put(path,row);
        new TreeScanner<Void,Void>() {
            String owner="";
            public Void visitClass(ClassTree t,Void v) {
                String prev=owner;
                owner=t.getSimpleName().toString();
                try {return super.visitClass(t,v);} finally {owner=prev;}
            }
            public Void visitMethod(MethodTree t,Void v) {
                int lo=line(u,t);
                long end=trees.getSourcePositions().getEndPosition(u,t);
                int hi=end<0?lo:(int)u.getLineMap().getLineNumber(Math.max(0,end-1));
                String name=t.getName().toString();
                if (name.equals("<init>") && !owner.isEmpty()) name=owner;
                Key k=new Key(path,lo,hi,name);
                int id=methods.size();
                Method m=new Method(id,k,prod);
                methods.add(m);
                methodIds.put(t,id);
                row[0]++;
                if (t.getBody()!=null) row[1]++;
                if (lo<=0 || hi<lo || end<0) count("badSpan");
                for (Key log:logKeys.getOrDefault(path,List.of()))
                    if (log.contains(path,lo,name,lo)) { logMapped.add(log); m.role|=1; }
                for (Key frame:stackKeys.getOrDefault(path,List.of()))
                    if (frame.contains(path,lo,name,lo)) { stackMapped.add(frame); m.role|=2; }
                if (m.role!=0) active.add(id);
                emit("M\t"+id+"\t"+k+"\t"+(prod?1:0));
                return super.visitMethod(t,v);
            }
            public Void visitMethodInvocation(MethodInvocationTree t,Void v) {
                explicitCalls.add(t); row[2]++; return super.visitMethodInvocation(t,v);
            }
            public Void visitNewClass(NewClassTree t,Void v) {
                explicitCalls.add(t); row[2]++; return super.visitNewClass(t,v);
            }
        }.scan(u,null);
    }
    // Index every source declaration in advance. External signatures cannot be local paths.
    void bind(CompilationUnitTree u) {
        index(u);
    }
    void bindMethods() {
        for (var item:declarations.entrySet())
            if (item.getValue().getLeaf() instanceof MethodTree m && methodIds.containsKey(m))
                methodElements.put(item.getKey(),methodIds.get(m));
    }
    int symbol(Element e) {
        if (e==null || !declarations.containsKey(e)) return 0;
        if (symbols.containsKey(e)) return symbols.get(e);
        int prev=current;
        current=0;
        for (TreePath p=declarations.get(e);p!=null;p=p.getParentPath()) {
            if (p.getLeaf() instanceof MethodTree t) {current=methodIds.getOrDefault(t,0); break;}
        }
        try {return super.symbol(e);} finally {current=prev;}
    }
    public Integer visitMethod(MethodTree t,Void v) {
        int enclosing=current;
        int previousStart=start;
        String previousMethod=method;
        current=methodIds.getOrDefault(t,0);
        // Keep captured values within nested classes, never accumulate unrelated locals.
        var saved=enclosing==0?null:new IdentityHashMap<>(definitions);
        if (saved==null) definitions.clear();
        try {return super.visitMethod(t,v);}
        finally {
            definitions.clear();
            if (saved!=null) definitions.putAll(saved);
            method=previousMethod; start=previousStart; current=enclosing;
        }
    }
    int node(Tree t,String op,String name,int decl) {
        String path=unit.getSourceFile().getName();
        int ln=line(unit,t);
        int id=++next;
        if(detail!=null && op.equals("call"))detail.call=id;
        nodes.add(new Node(path,ln,current,op,name,decl));
        inventory.get(path)[3]++;
        if (decl<0 || decl>=id) throw new IllegalStateException("dangling declaration");
        if (decl!=0 || op.equals("read") || op.equals("write")) {
            if (op.equals("read")||op.equals("write")) count(decl==0?"unboundAccess":"boundAccess");
        }
        if (op.equals("instance") || op.equals("static") || op.equals("local") || op.equals("parameter"))
            count("decl_"+op);
        if (current!=0) {
            Method m=methods.get(current);
            m.nodes++;
            if (EXPR.contains(op)) m.expr++;
            boolean invocation=op.equals("call") || op.equals("throw");
            if ((m.role&1)!=0 && op.equals("call")) {
                if (LOG.contains(name.toLowerCase(Locale.ROOT))) logRoots.add(id);
                else if (LOG_INFO && name.equalsIgnoreCase("logInfo")) {
                    logRoots.add(id);
                    count("logInfoCalls");
                }
            }
            if ((m.role&2)!=0 && invocation) frameRoots.add(id);
            if ((m.role&2)!=0 && OBS.contains(op)) {
                String stem=path.substring(path.lastIndexOf('/')+1,path.length()-5);
                String actual=m.key.name;
                if (observed.contains(stem+"\t"+actual+"\t"+ln)) exactRoots.add(id);
            }
            if (m.role!=0 && invocation) broadRoots.add(id);
        }
        emit("N\t"+id+"\t"+path+"\t"+ln+"\t"+current+"\t"+op+"\t"+name+"\t"+decl);
        return id;
    }
    void edge(Integer a,Integer b,String label) {
        if (a==null || b==null || a<=0 || b<=0 || a.equals(b)) return;
        if (a>next || b>next) throw new IllegalStateException("dangling edge");
        rev.add(b,a,label);
        if(detail!=null)detail.register(label,rev.count);
        count("edge_"+label);
        emit("E\t"+a+"\t"+b+"\t"+label);
    }
    Integer invoke(Tree t,List<? extends ExpressionTree> args,String name) {
        int prior=detail==null?0:detail.call;
        int site=super.invoke(t,args,name);
        if(detail!=null) {detail.call=prior;detail.sites.remove(t);}
        Element e=at(t);
        int target=methodElements.getOrDefault(e,0);
        Method caller=methods.get(current);
        if (caller!=null) caller.calls++;
        count("invocations");
        if (explicitCalls.remove(t)) {
            count("scannedSites");
            count(target!=0 ? "siteSource" : e instanceof ExecutableElement ? "siteOther" : "siteUncertain");
        } else count("syntheticSites");
        if (target!=0) {
            count("sourceCalls");
            if (caller!=null) {
                caller.sourceCalls++;
                forward.add(current,target,"calls");
                callers.add(target,current,"caller");
                emit("C\t"+current+"\t"+target+"\t"+site);
            }
        } else if (e instanceof ExecutableElement) {
            count("otherCalls"); if (caller!=null) caller.externalCalls++;
        } else {
            count("uncertainCalls"); if (caller!=null) caller.uncertainCalls++;
        }
        return site;
    }
    record Search(int[] dist,int[] prev,String[] how) {}
    Search search(int mode) {
        boolean method=mode>=5;
        int n=method?methods.size():nodes.size();
        int[] d=new int[n],p=new int[n],q=new int[n];
        String[] rel=new String[n];
        Arrays.fill(d,-1);
        int head=0,tail=0;
        List<Integer> roots=new ArrayList<>(method?active:logRoots);
        if (mode==0 || mode==1) roots.addAll(frameRoots);
        if (mode==2) roots.addAll(broadRoots);
        if (mode==4) roots.addAll(exactRoots);
        Collections.sort(roots);
        for (int v:roots) if(d[v]<0) { d[v]=0; q[tail++]=v; }
        Edges[] adj=switch(mode) {
            case 5 -> new Edges[]{forward};
            case 6 -> new Edges[]{callers};
            case 7 -> new Edges[]{forward,callers};
            default -> new Edges[]{rev};
        };
        while (head<tail) {
            int v=q[head++];
            if (d[v]>0) {
                int owner=method?v:nodes.get(v).owner;
                if (owner!=0 && (method || EXPR.contains(nodes.get(v).op))) {
                    Method m=methods.get(owner);
                    if (m.best[mode]<0) { m.best[mode]=d[v]; m.witness[mode]=v; }
                }
            }
            if(d[v]>=CAP)continue;
            for (Edges a:adj) for (int e=a.first(v);e!=0;e=a.link[e]) {
                int w=a.to[e];
                String how=a.rel[e];
                if(d[w]>=0 || how.equals("voidReceiver") || how.equals("indexedBuffer"))continue;
                if(mode==0 && (how.equals("receiver")||how.equals("unresolvedReceiver")))continue;
                d[w]=d[v]+1; p[w]=v; rel[w]=how; q[tail++]=w;
            }
        }
        totals.put("visited_"+MODES[mode],(long)tail);
        return new Search(d,p,rel);
    }
    String point(int id,boolean method) {
        if (method) return methods.get(id).key.toString();
        Node n=nodes.get(id);
        return id+"@"+n.path+":"+n.line+"/"+n.op+"/"+n.name;
    }
    void output() {
        totals.put("unvisitedSites",(long)explicitCalls.size());
        totals.put("edges",(long)rev.count);
        totals.put("nodes",(long)next);
        totals.put("methodEdges",(long)forward.count);
        totals.put("methods",(long)methods.size()-1);
        totals.put("boundMethods",(long)new HashSet<>(methodElements.values()).size());
        totals.put("logMethods",(long)logMapped.size());
        totals.put("frameMethods",(long)stackMapped.size());
        totals.put("logs",(long)logRoots.size());
        if (LOG_INFO) {
            long owners=logRoots.stream().map(id->nodes.get(id).owner).distinct().count();
            long matched=active.stream().filter(id->(methods.get(id).role&1)!=0).count();
            totals.put("logOwners",owners);
            totals.put("logWithoutCall",matched-owners);
        }
        totals.put("frameCalls",(long)frameRoots.size());
        totals.put("exactFrameNodes",(long)exactRoots.size());
        totals.put("wideCalls",(long)broadRoots.size());
        for (var e:inventory.entrySet()) {
            int[] a=e.getValue();
            outStream.println("F\t"+e.getKey()+"\t"+a[0]+"\t"+a[1]+"\t"+a[2]+"\t"+a[3]);
        }
        for (int j=0;j<MODES.length;j++) {
            Search s=search(j);
            // Emit the full reachable search tree once, rather than one route per candidate.
            for (int i=1;i<s.dist.length;i++) if (s.dist[i]>=0)
                outStream.println("P\t"+j+"\t"+i+"\t"+s.prev[i]+"\t"+s.how[i]+"\t"+point(i,j>=5));
        }
        for (int i=1;i<methods.size();i++) {
            Method m=methods.get(i);
            StringBuilder sb=new StringBuilder("R\t"+i+"\t"+m.key+"\t"+m.nodes+"\t"+m.expr+"\t"+m.calls+
                "\t"+m.sourceCalls+"\t"+m.externalCalls+"\t"+m.uncertainCalls+"\t"+m.role);
            for (int j=0;j<MODES.length;j++) sb.append("\t").append(m.best[j]).append("\t").append(m.witness[j]);
            outStream.println(sb);
        }
        if(extra!=null)extra.run();
        if(Boolean.getBoolean("whole.placebo"))new Placebo(this,randomSeed).run();
        for (var e:totals.entrySet()) outStream.println("S\t"+e.getKey()+"\t"+e.getValue());
        outStream.println("D\t"+HexFormat.of().formatHex(digest.digest()));
        outStream.flush();
        if (outStream.checkError()) throw new IllegalStateException("truncated output");
    }
    static final class Errors implements DiagnosticListener<JavaFileObject> {
        boolean parsed;
        int syntax, attribution;
        Map<String,Integer> byCode=new TreeMap<>();
        public void report(Diagnostic<? extends JavaFileObject> d) {
            if (d.getKind()!=Diagnostic.Kind.ERROR) return;
            if (parsed) attribution++; else syntax++;
            byCode.merge(d.getCode(),1,Integer::sum);
        }
    }
    static String text(DataInputStream in) throws IOException {
        return new String(bytes(in),StandardCharsets.UTF_8);
    }
    static byte[] bytes(DataInputStream in) throws IOException {
        int n=in.readInt();
        if (n<0 || n>268435456) throw new IOException("invalid input length "+n);
        byte[] b=new byte[n]; in.readFully(b); return b;
    }
    static List<Key> keys(DataInputStream in) throws IOException {
        List<Key> k=new ArrayList<>();
        for (int n=in.readInt();n>0;n--) k.add(Key.parse(text(in)));
        return k;
    }
    static void runCase(DataInputStream in, PrintStream out,boolean dump) throws Exception {
        var logs=keys(in);
        var frames=keys(in);
        var lines=new HashSet<String>();
        for (int n=in.readInt();n>0;n--) lines.add(text(in));
        var seeds=new Seeds(logs,frames,lines);
        var files=new TreeMap<String,Source>();
        var units=new ArrayList<JavaFileObject>();
        var modules=new ArrayList<JavaFileObject>();
        for (int n=in.readInt();n>0;n--) {
            String name=text(in);
            Source f=new Source(name,in.readInt(),bytes(in));
            if (files.put(name,f)!=null) throw new IOException("duplicate "+name);
            if(name.endsWith("/module-info.java") || name.equals("module-info.java"))modules.add(f);
            else units.add(f);
        }
        var compiler=ToolProvider.getSystemJavaCompiler();
        var errors=new Errors();
        try (var manager=compiler.getStandardFileManager(null,Locale.ROOT,StandardCharsets.UTF_8)) {
            var options=List.of("-proc:none","-implicit:none","-classpath",System.getProperty("whole.signatures","/nonexistent-whole-graph-empty"),"-sourcepath","/nonexistent-whole-graph-empty","-Xmaxerrs","1000000");
            var task=(JavacTask) compiler.getTask(null,manager,errors,options,null,units);
            var g=new Whole(Trees.instance(task),seeds,out,dump);
            List<CompilationUnitTree> parsed=new ArrayList<>();
            for (var u:task.parse()) {
                parsed.add(u);
                if(g.detail!=null)g.detail.syntax(u,g.trees);
                g.inventory(u,(files.get(u.getSourceFile().getName()).flags & 1)!=0);
            }
            if (!modules.isEmpty()) {
                var aux=(JavacTask)compiler.getTask(null,manager,errors,options,null,modules);
                for (var u:aux.parse()) {
                    String path=u.getSourceFile().getName();
                    if(g.detail!=null)g.detail.syntax(u,Trees.instance(aux));
                    if (!g.parsed.add(path)) throw new IllegalStateException(path);
                    g.inventory.put(path,new int[4]);
                    g.count("moduleDescriptors");
                }
            }
            if (!files.keySet().equals(g.parsed)) throw new IllegalStateException("mismatched paths");
            errors.parsed=true;
            task.analyze();
            for (var u:parsed) g.bind(u);
            g.bindMethods();
            for (var u:parsed) g.scan(u,null);
            g.totals.put("syntax",(long)errors.syntax);
            g.totals.put("diagnostics",(long)errors.attribution);
            for (var e:errors.byCode.entrySet()) out.println("X\t"+e.getKey()+"\t"+e.getValue());
            if(g.detail!=null) {g.detail.reconcile();g.detail.balance();}
            g.output();
        }
    }
    public static void main(String[] args) throws Exception {
        System.setProperty("atlas.receivers","true");
        DataInputStream in=new DataInputStream(new BufferedInputStream(System.in,1<<20));
        PrintStream out=new PrintStream(new BufferedOutputStream(System.out,1<<20),false,StandardCharsets.UTF_8);
        while(true) {
            int signal=in.read();
            if (signal<0)break;
            if (signal!=1 && signal!=2) throw new IOException("protocol");
            runCase(in,out,signal==2);
        }
    }
}
