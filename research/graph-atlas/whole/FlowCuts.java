import com.sun.source.tree.ClassTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.VariableTree;
import com.sun.source.util.Trees;
import java.io.PrintStream;
import java.util.*;
import javax.lang.model.element.VariableElement;

final class FlowCuts extends VariableCoverage {
    static final String[] NAMES={"full","local","parameter","instance","static","localsAndParams","fields","variables"};
    static final int[] MASK={0,1,2,4,8,3,12,15};
    final Map<String,Set<String>> types=new TreeMap<>();
    final Map<String,long[]> explicitByFile=new HashMap<>();
    static final List<String> STATUS=List.of("siteSource","siteOther","siteUncertain","unvisitedSites");

    FlowCuts(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    @Override void inventory(CompilationUnitTree unit,boolean prod) {
        super.inventory(unit,prod);
        for (var t:unit.getTypeDecls()) {
            if (!(t instanceof ClassTree c) || c.getSimpleName().length()==0) continue;
            String name=(unit.getPackageName()==null ? "" : unit.getPackageName()+".")+c.getSimpleName();
            types.computeIfAbsent(name,x->new TreeSet<>()).add(unit.getSourceFile().getName());
        }
    }

    @Override void count(String key) {
        super.count(key);
        int i=switch(key) {
            case "siteSource" -> 0;
            case "siteOther" -> 1;
            case "siteUncertain" -> 2;
            default -> -1;
        };
        if (i<0) return;
        var path=unit.getSourceFile().getName();
        explicitByFile.computeIfAbsent(path,x->new long[4])[i]++;
    }

    void bindingCoverage() {
        var files=new HashSet<String>();
        for (var item:types.entrySet()) {
            var group=item.getValue();
            if (group.size()<2) continue;
            count("cut_duplicate_types");
            outStream.println("GROUP43\t"+item.getKey()+"\t"+String.join("\t",group));
            files.addAll(group);
        }
        totals.put("cut_duplicate_files",(long)files.size());
        require(inventory.keySet().containsAll(explicitByFile.keySet()),"unknown file");
        for (var entry:inventory.entrySet()) {
            var file=entry.getKey();
            if (!production.containsKey(file)) {
                require(entry.getValue()[2]==0 && !explicitByFile.containsKey(file),"descriptor has sites");
                continue;
            }
            var calls=explicitByFile.getOrDefault(file,new long[4]);
            String group=(production.get(file)?"production":"other")+(files.contains(file)?"_conflict":"_ordinary");
            calls[3]=entry.getValue()[2]-calls[0]-calls[1]-calls[2];
            require(calls[3]>=0,"too many explicit sites");
            for (int j=0;j<calls.length;j++) totals.merge("cut_"+STATUS.get(j)+"_"+group,calls[j],Long::sum);
        }
        var bound=new HashSet<>(methodElements.values());
        for (int i=1;i<methods.size();i++) {
            var m=methods.get(i);
            boolean conflict=files.contains(m.key.path());
            String group=(m.production?"production":"other")+(conflict?"_conflict":"_ordinary");
            count("cut_bind_"+group+(bound.contains(i)?"_bound":"_missing"));
            if (!bound.contains(i)) outStream.println("MISSED43\t"+i+"\t"+group+"\t"+m.expr+"\t"+m.role);
        }
    }

    static int edgeKind(String op) {
        return switch(op) {
            case "local" -> 1;
            case "parameter" -> 2;
            case "instance" -> 4;
            case "static" -> 8;
            default -> throw new IllegalStateException(op);
        };
    }

    static void require(boolean value,String what) {
        if (!value) throw new IllegalStateException(what);
    }

    byte[] inspect() {
        byte[] kinds=new byte[rev.count+1];
        var stores=new BitSet();
        for (int i=1;i<nodes.size();i++) {
            Node n=nodes.get(i);
            int loads=0, uses=0;
            for (int e=rev.first(i);e!=0;e=rev.link[e]) {
                int source=rev.to[e];
                Node from=nodes.get(source);
                switch (rev.rel[e]) {
                    case "load" -> {
                        require(n.op().equals("read") && n.decl()==source && edgeKind(from.op())>=4,"load target");
                        kinds[e]=(byte)edgeKind(from.op());
                        loads++;
                    }
                    case "store" -> {
                        require(from.op().equals("write") && from.decl()==i && edgeKind(n.op())>=4,"store source");
                        require(!stores.get(source),"duplicate store");
                        stores.set(source);
                        kinds[e]=(byte)edgeKind(n.op());
                    }
                    case "use" -> {
                        require(n.op().equals("read"),"use target");
                        if (n.decl()==0) {
                            count("cut_unbound_use");
                            continue;
                        }
                        int scope=edgeKind(nodes.get(n.decl()).op());
                        require(scope<=2 && (source==n.decl() ||
                            (from.op().equals("write") && from.decl()==n.decl())),"use declaration");
                        kinds[e]=(byte)scope;
                        uses++;
                    }
                }
            }
            if (n.decl()==0 || !n.op().equals("read")) continue;
            String name=nodes.get(n.decl()).op();
            if (edgeKind(name)>=4) require(loads==1 && uses==0,"missing load");
            else {
                require(loads==0,"load on local");
                if (uses==0) count("cut_"+name+"_missing_use");
                if (uses>1) count("cut_"+name+"_joined");
            }
            count("cut_"+name+"_reads");
        }
        for (int i=1;i<nodes.size();i++) {
            Node n=nodes.get(i);
            if (n.decl()==0 || !n.op().equals("write")) continue;
            String name=nodes.get(n.decl()).op();
            require(stores.get(i)==(edgeKind(name)>=4),"missing store");
            count("cut_"+name+"_writes");
        }
        return kinds;
    }

    int[] reach(byte[] kinds,int mask) {
        int[] best=new int[methods.size()], distance=new int[nodes.size()], queue=new int[nodes.size()];
        Arrays.fill(best,-1);
        Arrays.fill(distance,-1);
        int tail=0;
        for (var seeds:List.of(logRoots,frameRoots)) for (int root:seeds)
            if (distance[root]<0) {distance[root]=0; queue[tail++]=root;}
        for (int head=0;head<tail;head++) {
            int v=queue[head];
            Node n=nodes.get(v);
            int m=n.owner();
            if (distance[v]>0 && m>0 && best[m]<0 && EXPR.contains(n.op())) best[m]=distance[v];
            for (int e=rev.first(v);e!=0;e=rev.link[e]) {
                int w=rev.to[e];
                if (distance[w]>=0 || (kinds[e]&mask)!=0) continue;
                if (rev.rel[e].equals("voidReceiver") || rev.rel[e].equals("indexedBuffer")) continue;
                distance[w]=distance[v]+1;
                queue[tail++]=w;
            }
        }
        return best;
    }

    @Override void output() {
        bindingCoverage();
        for (var entry:declarations.entrySet()) {
            var p=entry.getValue();
            if (!(p.getLeaf() instanceof VariableTree v) || !(entry.getKey() instanceof VariableElement e)) continue;
            String scope=syntax.get(v);
            if (scope==null || !symbols.containsKey(e)) continue;
            String kind=kind(e);
            count("cut_syntax_"+scope+"_"+kind);
            if (scope.equals(field(e) ? "field" : kind)) continue;
            var u=p.getCompilationUnit();
            long pos=trees.getSourcePositions().getStartPosition(u,v);
            outStream.println("SCOPE43\t"+u.getSourceFile().getName()+"\t"+pos+"\t"+line(u,v)+"\t"+
                p.getParentPath().getLeaf().getKind()+"\t"+scope+"\t"+kind+"\t"+e.getKind());
        }
        var kinds=inspect();
        int[][] depths=new int[MASK.length][];
        for (int j=0;j<MASK.length;j++) depths[j]=reach(kinds,MASK[j]);
        int[] full=depths[0], all=depths[MASK.length-1];
        for (int m=1;m<methods.size();m++) {
            if (full[m]<0) {
                for (int[] d:depths) require(d[m]<0,"new reachable method");
                continue;
            }
            StringBuilder sb=new StringBuilder("CUT43\t"+m);
            for (int j=0;j<MASK.length;j++) {
                int d=depths[j][m];
                require(d<0 || d>=full[m],"shortened path");
                require(all[m]<0 || (d>0 && d<=all[m]),"inconsistent cuts");
                sb.append('\t').append(d);
                if (d<0) count("cut_"+NAMES[j]+"_lost");
                else if (d>full[m]) count("cut_"+NAMES[j]+"_longer");
            }
            outStream.println(sb);
        }
        super.output();
    }
}
