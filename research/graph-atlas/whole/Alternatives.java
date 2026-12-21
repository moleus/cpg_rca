import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.*;
import java.util.*;

/** Read-only projection. No labels or scores enter this class. */
final class Alternatives extends VariableCoverage {
    record Site(int ordinal,int owner,String name,int start,int selector) {}
    final Map<String,Set<Integer>> pairs=new TreeMap<>();
    final Map<Tree,Site> relevant=new IdentityHashMap<>();
    final SortedSet<Integer> exact=new TreeSet<>();
    final Set<String> callersWanted=new HashSet<>();
    final ByteArrayOutputStream coords=new ByteArrayOutputStream();
    int ordinal, lastLine, site, missing, mismatch, arguments, returns, fileCount;
    final boolean original;
    Alternatives(Trees t,Seeds s,PrintStream out,boolean dump) throws Exception {
        super(t,s,out,dump);
        original=observed.remove("@original");
        for (String line:observed) if(line.startsWith("@pair\t")) {
            String[] a=line.split("\t");
            String caller=a[1]+"\t"+a[2];
            callersWanted.add(caller);
            pairs.computeIfAbsent(caller+"\t"+a[4],k->new TreeSet<>()).add(Integer.parseInt(a[3]));
        }
    }

    // Before attribution. Ordered by compilation unit and javac TreeScanner preorder.
    void varint(int n) {
        while ((n&~127)!=0) {coords.write(128|(n&127));n>>>=7;}
        coords.write(n);
    }
    static int zig(int n) {return (n<<1)^(n>>31);}
    final Map<Integer,String> owners=new HashMap<>();
    void note(CompilationUnitTree u,Tree t,int owner) {
        Tree select=t instanceof MethodInvocationTree c?c.getMethodSelect():((NewClassTree)t).getIdentifier();
        int start=line(u,t), end=-1;
        if(select!=null) {
            var pos=trees.getSourcePositions();
            long lo=pos.getStartPosition(u,select), hi=pos.getEndPosition(u,select);
            if(lo>=0 && hi>lo) end=(int)u.getLineMap().getLineNumber(hi-1);
        }
        if(end<=0) count("selectorMissing");
        if(start<=0) count("startMissing");
        if(t instanceof NewClassTree) count("newCalls");
        ++ordinal;
        varint(1+zig(start-lastLine)); lastLine=start;
        varint((zig(end-start)<<1)|(t instanceof NewClassTree?1:0));
        if(owner==0 || callersWanted.isEmpty())return;
        String caller=owners.computeIfAbsent(owner,i->Extra.key(methods.get(i)));
        if(!callersWanted.contains(caller))return;
        String name=select instanceof MemberSelectTree m?m.getIdentifier().toString():String.valueOf(select);
        if(t instanceof NewClassTree || name.equals("super") || name.equals("this"))name="<init>";
        if(pairs.containsKey(caller+"\t"+name))
            relevant.put(t,new Site(ordinal,owner,name,start,end));
    }
    @Override void inventory(CompilationUnitTree u,boolean prod) {
        int begin=ordinal; lastLine=0;
        super.inventory(u,prod);
        int n=ordinal-begin;
        if(n!=inventory.get(u.getSourceFile().getName())[2])throw new IllegalStateException("syntax count");
        varint(0); varint(n); // end of unit followed by call count
        ++fileCount;
    }
    void candidate(Site p,int id) {
        String caller=owners.get(p.owner);
        boolean hit=false;
        for(int line:pairs.get(caller+"\t"+p.name))
            if(line==p.start || line==p.selector)hit=true;
        if(hit && id>0)exact.add(id);
        outStream.println("K\t"+p.ordinal+"\t"+p.owner+"\t"+p.name+"\t"+p.start+"\t"+p.selector+"\t"+id);
    }
    @Override Integer invoke(Tree t,List<? extends ExpressionTree> args,String name) {
        int enclosing=site;
        site=next+1;
        try {
            int id=super.invoke(t,args,name);
            if(id!=site)throw new IllegalStateException("invocation ID");
            Site p=relevant.remove(t);
            if(p!=null) {
                if(nodes.get(id).line()!=p.start || nodes.get(id).owner()!=p.owner)
                    throw new IllegalStateException("coordinate changed "+p);
                candidate(p,id);
            }
            return id;
        } finally {site=enclosing;}
    }

    static boolean operand(Edges rev,int a,int call) {
        for(int e=rev.first(call);e!=0;e=rev.link[e])
            if(rev.to[e]==a && rev.rel[e].equals("operand"))return true;
        return false;
    }
    @Override void edge(Integer a,Integer b,String label) {
        int before=rev.count;
        super.edge(a,b,label);
        if(before==rev.count)return;
        if(label.equals("argument")) {
            arguments++;
            if(site<=0 || !nodes.get(site).op().equals("call"))missing++;
            else if(!operand(rev,a,site))mismatch++;
        } else if(label.equals("return")) {
            returns++;
            if(site<=0 || b!=site || !nodes.get(site).op().equals("call"))missing++;
        }
    }

    static int transition(int bit,String r,boolean values,boolean consistent) {
        if(r.equals("voidReceiver") || r.equals("indexedBuffer") ||
            (values && (r.equals("receiver") || r.equals("unresolvedReceiver"))))return -1;
        if(!consistent)return 0;
        return switch(r) {
            case "return" -> 1;
            case "argument" -> bit==1?-1:0;
            case "store","load" -> 0;
            default -> bit;
        };
    }

    // Edge indices reconstruct both IDs and relations even with parallel edges.
    static final class Walk {
        final int[] parent,edge,queue;
        int tail;
        Walk(Edges rev,int n,Collection<Integer> roots,boolean values,boolean consistent) {
            parent=new int[2*n];edge=new int[2*n];queue=new int[2*n];
            for(int root:roots) if(parent[2*root]==0) {
                queue[tail++]=root*2;
                parent[root*2]=-1;
            }
            for(int h=0;h<tail;h++) {
                int k=queue[h];
                for(int e=rev.first(k>>1);e!=0;e=rev.link[e]) {
                    int bit=transition(k&1,rev.rel[e],values,consistent);
                    if(bit<0)continue;
                    int child=2*rev.to[e]+bit;
                    if(parent[child]!=0)continue;
                    parent[child]=k;edge[child]=e;queue[tail++]=child;
                }
            }
        }
        // Flags: 1 store/load, 2 supplied, 4 inconsistent, 8 repeated node.
        int[] describe(Edges rev,int key,StringBuilder path) {
            int flags=0,dist=0,last=0;
            boolean entered=false;
            Set<Integer> ids=new HashSet<>();
            for(int k=key;k!=-1;k=parent[k]) {
                if(!ids.add(k>>1))flags|=8;
                if(path!=null) {
                    if(dist!=0)path.append(' ');
                    path.append(k>>1);
                }
                if(parent[k]==-1)break;
                int e=edge[k];
                String how=rev.rel[e];
                if(how.equals("return") && entered)flags|=4;
                if(how.equals("argument"))entered=true;
                if(how.equals("load") || how.equals("store"))entered=false;
                if(how.equals("load") && last!=0 && rev.rel[last].equals("store"))flags|=1;
                last=e;dist++;
            }
            if((flags&1)!=0 && "argument".equals(rev.rel[edge[key]]))flags|=2;
            return new int[]{dist,flags};
        }
    }

    void walk(int channel,SortedSet<Integer> roots) {
        int mode=channel%2;
        boolean plain=channel<2;
        if(plain)super.search(mode); // independent historical FIFO and cap, all declarations
        Walk w=new Walk(rev,nodes.size(),roots,mode==0,!plain);
        totals.put("states"+channel,(long)w.tail);
        boolean[] seen=new boolean[methods.size()];
        for(int i=0;i<w.tail;i++) {
            int key=w.queue[i],v=key>>1;
            Node node=nodes.get(v);
            int id=node.owner();
            if(w.parent[key]<0 || id==0 || seen[id] || !EXPR.contains(node.op()))continue;
            seen[id]=true;
            StringBuilder path=original && channel<4?new StringBuilder():null;
            int[] d=w.describe(rev,key,path);
            if(!plain && (d[1]&4)!=0)throw new IllegalStateException("illegal route");
            Method m=methods.get(id);
            if(plain && (m.best[mode]!=(d[0]>CAP?-1:d[0]) ||
                m.witness[mode]!=(d[0]>CAP?0:v)))throw new IllegalStateException("legacy witness");
            outStream.println("B\t"+channel+"\t"+id+"\t"+d[0]+"\t"+d[1]+"\t"+v+(path==null?"":"\t"+path));
        }
        if(plain)for(int i=1;i<seen.length;i++)
            if(!seen[i] && methods.get(i).best[mode]>=0)throw new IllegalStateException("lost method");
    }
    @Override void output() {
        totals.put("unvisitedSites",(long)explicitCalls.size());
        for(var p:relevant.values())candidate(p,0);
        outStream.println("Y\t"+fileCount+"\t"+ordinal+"\t"+Base64.getEncoder().encodeToString(coords.toByteArray()));
        totals.put("checkedArguments",(long)arguments);
        totals.put("checkedReturns",(long)returns);
        totals.put("siteMissing",(long)missing);
        totals.put("operandMismatch",(long)mismatch);
        if(missing!=0 || mismatch!=0 || arguments!=totals.getOrDefault("edge_argument",0L)
            || returns!=totals.getOrDefault("edge_return",0L))
            throw new IllegalStateException("shortcut violation: "+missing+"/"+mismatch+"/"+arguments);
        totals.put("edges",(long)rev.count);
        totals.put("methods",(long)methods.size()-1);
        totals.put("nodes",(long)next);
        totals.put("logs",(long)logRoots.size());
        totals.put("frameCalls",(long)frameRoots.size());
        totals.put("pairRoots",(long)exact.size());
        for(var e:inventory.entrySet()) {
            int[] a=e.getValue();
            outStream.println("F\t"+e.getKey()+"\t"+a[0]+"\t"+a[1]+"\t"+a[2]+"\t"+a[3]);
        }
        SortedSet<Integer> roots=new TreeSet<>(logRoots);
        roots.addAll(frameRoots);
        for(int j=0;j<4;j++)walk(j,roots);
        if(!exact.isEmpty()) {
            for(int j=4;j<6;j++)walk(j,exact);
            if(!original) {
                roots.addAll(exact);
                for(int j=6;j<8;j++)walk(j,roots);
            }
        }
        for(int i=1;i<methods.size();i++) {
            Method m=methods.get(i);
            outStream.println("R\t"+i+"\t"+m.key+"\t"+m.role+"\t"+(m.production?1:0));
        }
        for(var e:totals.entrySet())outStream.println("S\t"+e.getKey()+"\t"+e.getValue());
        outStream.println("D\t"+HexFormat.of().formatHex(digest.digest()));
        outStream.flush();
        if(outStream.checkError())throw new IllegalStateException("truncated output");
    }
}
