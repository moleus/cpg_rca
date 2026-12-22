import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.*;
import java.util.*;

/** Observe the already-built graph. No targets participate in graph or root construction. */
final class Witness65 extends VariableCoverage {
    final Seeds seeds;
    final Set<Integer> targets=new TreeSet<>();
    final Map<String,SortedSet<Integer>> roots=new LinkedHashMap<>();
    final Map<Integer,Set<Integer>> coordinates=new TreeMap<>();
    int site, arguments, returns;
    int[] argSite=new int[1024], ordinary;
    final Map<String,int[]> checks=new LinkedHashMap<>();

    Witness65(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
        seeds=s;
        try (var in=new BufferedReader(new InputStreamReader(
                Witness65.class.getResourceAsStream("/targets.txt")))) {
            in.lines().map(Integer::parseInt).forEach(targets::add);
        }
    }

    static void require(boolean good) {
        if (!good) throw new IllegalStateException("observer disagreement");
    }

    @Override Integer invoke(Tree t,List<? extends ExpressionTree> args,String name) {
        int enclosing=site;
        site=next+1;
        int v=super.invoke(t,args,name);
        require(site==v);
        site=enclosing;
        return v;
    }

    @Override void edge(Integer a,Integer b,String label) {
        int last=rev.count;
        super.edge(a,b,label);
        if (last==rev.count) return;
        if (label.equals("argument")) {
            require(site>0 && nodes.get(site).op().equals("call") && Alternatives.operand(rev,a,site));
            if (rev.count>=argSite.length) argSite=Arrays.copyOf(argSite,rev.to.length);
            argSite[rev.count]=site;
            arguments++;
        } else if (label.equals("return")) {
            require(b==site && nodes.get(site).op().equals("call"));
            returns++;
        }
    }

    void record(String type,Object... fields) {
        var line=new StringBuilder("O65\t"+type);
        for (Object x: fields) line.append('\t').append(x);
        outStream.println(line);
    }

    void observe() {
        var probe=new Extra(this,seeds);
        probe.observed();
        var logs=new TreeSet<Integer>();
        var frames=new TreeSet<Integer>();
        var exact=new TreeSet<Integer>();
        var broad=new TreeSet<Integer>();
        for (var m:methods) if (m!=null) {
            var k=m.key;
            int role=0;
            for (var a:seeds.logs()) if (a.contains(k.path(),k.lo(),k.name(),k.lo())) role|=1;
            for (var a:seeds.frames()) if (a.contains(k.path(),k.lo(),k.name(),k.lo())) role|=2;
            require(role==m.role);
        }
        int index=0;
        for (String line:new TreeSet<>(observed)) {
            int p=line.lastIndexOf('\t'), ln=Integer.parseInt(line.substring(p+1));
            String key=line.substring(0,p);
            int count=0,id=0;
            for (var m:methods) if (m!=null && Extra.key(m).equals(key) &&
                    ln>=m.key.lo() && ln<=m.key.hi()) {
                count++; id=m.id;
            }
            if (count==1) coordinates.computeIfAbsent(id,k->new TreeSet<>()).add(ln);
            record("coord",++index,ln,count,count==1?id:0);
        }
        for (int v=1;v<nodes.size();v++) {
            var n=nodes.get(v);
            if (n.owner()==0) continue;
            var m=methods.get(n.owner());
            boolean call=n.op().equals("call"), inv=call || n.op().equals("throw");
            if ((m.role&1)!=0 && call && (LOG.contains(n.name().toLowerCase(Locale.ROOT)) ||
                    (LOG_INFO && "logInfo".equalsIgnoreCase(n.name())))) logs.add(v);
            if ((m.role&2)!=0 && inv) frames.add(v);
            if (coordinates.containsKey(m.id)) {
                if (inv) broad.add(v);
                if (coordinates.get(m.id).contains(n.line()) && OBS.contains(n.op())) exact.add(v);
            }
            if (logs.contains(v)||frames.contains(v)||exact.contains(v)||broad.contains(v))
                record("seed",v,m.id,n.line(),n.op(),m.role,logs.contains(v)?1:0,frames.contains(v)?1:0,
                       exact.contains(v)?1:0,broad.contains(v)?1:0);
        }
        require(new ArrayList<>(logs).equals(logRoots) && new ArrayList<>(frames).equals(frameRoots));
        require(probe.rawLines.equals(exact) && probe.rawCalls.equals(broad));
        for (var part:List.of("ordinary","log","frame","line","method","lineOnly","methodOnly"))
            roots.put(part,new TreeSet<>());
        for (String name:List.of("ordinary","log","line","method")) roots.get(name).addAll(logs);
        for (String name:List.of("ordinary","frame")) roots.get(name).addAll(frames);
        for (String name:List.of("line","lineOnly")) roots.get(name).addAll(exact);
        for (String name:List.of("method","methodOnly")) roots.get(name).addAll(broad);
    }

    // Keep original edge IDs and iteration order when masking test/non-product nodes.
    Edges productEdges;
    boolean product(int i) {return production.get(nodes.get(i).path());}
    void controls() {
        productEdges=new Edges();
        productEdges.head=new int[rev.head.length];
        productEdges.link=new int[rev.link.length];
        productEdges.to=rev.to;
        productEdges.rel=rev.rel;
        productEdges.count=rev.count;
        for (int v=1;v<nodes.size();v++) if (product(v)) {
            int last=0;
            for (int e=rev.first(v);e!=0;e=rev.link[e]) if (product(rev.to[e])) {
                if (last==0) productEdges.head[v]=e;
                else productEdges.link[last]=e;
                last=e;
            }
        }
        for (String name:List.of("line","method")) {
            var set=new TreeSet<>(roots.get(name));
            set.removeIf(v->!product(v));
            roots.put(name+"ProdSeed",set);
            roots.put(name+"ProdWalk",set);
        }
        var same=new TreeSet<>(roots.get("methodOnly"));
        same.retainAll(roots.get("lineOnly"));
        same.addAll(logRoots);
        roots.put("aligned",same);
    }

    void path(String mode,int id,Alternatives.Walk w,int end,int distance) {
        int[] states=new int[distance+1];
        for (int j=distance;j>=0;j--) {
            states[j]=end;
            end=w.parent[end];
        }
        require(end==-1);
        for (int j=0;j<=distance;j++) {
            int k=states[j], v=k>>1, e=w.edge[k];
            Node n=nodes.get(v);
            int d=n.decl();
            Node decl=d==0?null:nodes.get(d);
            String rel=e==0?"root":rev.rel[e];
            int call=rel.equals("argument")?argSite[e]:rel.equals("return")?states[j-1]>>1:0;
            if (j>0) {
                int prev=states[j-1]>>1;
                require(rev.to[e]==v);
                boolean found=false;
                for(int b=rev.first(prev);b!=0;b=rev.link[b]) if(b==e) found=true;
                require(found);
                if (rel.equals("load")) require(nodes.get(prev).decl()==v);
                if (rel.equals("store")) require(d==prev);
            }
            record("edge",mode,id,j,v,n.owner(),n.line(),n.op(),d,d==0?"":decl.op(),
                   d==0?0:decl.owner(),d==0?0:decl.line(),e,rel,call,call==0?0:nodes.get(call).line(),
                   ordinary[v],k&1,product(v)?1:0);
        }
    }

    void walk(String name,boolean values,boolean consistent) {
        var set=roots.get(name);
        String mode=name+"_"+(values?"values":"receiver")+"_"+(consistent?"filtered":"plain");
        var w=new Alternatives.Walk(name.endsWith("ProdWalk")?productEdges:rev,nodes.size(),set,values,consistent);
        int[] best=new int[methods.size()],keys=new int[best.length];
        Arrays.fill(best,-1);
        if (mode.equals("ordinary_receiver_plain")) {
            ordinary=new int[nodes.size()];
            Arrays.fill(ordinary,-1);
        }
        int count=0,production=0,maximum=0;
        for (int h=0;h<w.tail;h++) {
            int key=w.queue[h], v=key>>1, parent=w.parent[key];
            if (mode.equals("ordinary_receiver_plain")) ordinary[v]=parent<0?0:1+ordinary[parent>>1];
            Node n=nodes.get(v);
            int id=n.owner();
            if (parent<0 || id==0 || best[id]>=0 || !EXPR.contains(n.op())) continue;
            int[] d=w.describe(rev,key,null);
            require(!consistent || (d[1]&4)==0);
            best[id]=d[0]; keys[id]=key;
            maximum=Math.max(maximum,d[0]);
            count++;
            if (methods.get(id).production) production++;
        }
        if (!consistent && !values && Set.of("ordinary","line","method","frame").contains(name))
            checks.put(name,best);
        if (!consistent && values && name.equals("ordinary")) checks.put("values",best);
        if (Witness65.class.getResource("/ranks.txt")!=null) {
            var bytes=java.nio.ByteBuffer.allocate(4*(best.length-1));
            for (int i=1;i<best.length;i++) bytes.putInt(best[i]);
            record("projection",mode,Base64.getEncoder().encodeToString(bytes.array()));
        }
        record("walk",mode,set.size(),w.tail,count,production,maximum);
        for (int id:targets) {
            int length=best[id];
            int flags=length<0?0:w.describe(rev,keys[id],null)[1];
            record("route",mode,id,length,flags);
            if (length>0) path(mode,id,w,keys[id],length);
        }
    }

    @Override void output() {
        require(arguments==totals.getOrDefault("edge_argument",0L) &&
                returns==totals.getOrDefault("edge_return",0L));
        observe();
        controls();
        for (String name:roots.keySet()) for (boolean values:new boolean[]{false,true})
            for (boolean filter:new boolean[]{false,true}) walk(name,values,filter);
        // Verify all declarations against a separate implementation of the original BFS.
        var ref=new Extra(this,seeds);
        ref.walk("auditLine",logRoots,roots.get("lineOnly"),-1,false);
        ref.walk("auditMethod",logRoots,roots.get("methodOnly"),-1,false);
        ref.walk("auditFrame",frameRoots,List.of(),-1,false);
        for (int j=0;j<3;j++) {
            String name=List.of("line","method","frame").get(j);
            for (int i=1;i<methods.size();i++) {
                int d=checks.get(name)[i];
                require(ref.columns.get(j)[i]==(d>CAP?-1:d));
            }
        }
        totals.keySet().removeIf(k->k.startsWith("extra_audit"));
        for (int i=1;i<methods.size();i++) {
            Method m=methods.get(i);
            record("depth",i,m.production?1:0,m.role,checks.get("values")[i],checks.get("ordinary")[i],
                    checks.get("line")[i],checks.get("method")[i]);
        }
        super.output();
    }
}
