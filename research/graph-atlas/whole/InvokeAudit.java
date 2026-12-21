import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import java.util.*;

/** Passive observer of Whole.invoke. No new nodes, edges, or method ownership. */
final class InvokeAudit {
    final Whole g;
    record Context(String kind, int line, boolean deferred) {}
    final IdentityHashMap<Tree,Context> syntax = new IdentityHashMap<>();
    final long[][][] cells = new long[2][3][2];
    final Map<Integer,int[]> incoming = new TreeMap<>();
    final Set<Tree> visited = Collections.newSetFromMap(new IdentityHashMap<>());
    int active, args, returns;
    long allArgs, allReturns, repeated;

    InvokeAudit(Whole g) { this.g=g; }

    void capture(CompilationUnitTree u) {
        new TreePathScanner<Void,Void>() {
            void add(Tree site) {
                boolean deferred=false;
                String kind="other";
                for (TreePath p=getCurrentPath().getParentPath(); p!=null; p=p.getParentPath()) {
                    Tree t=p.getLeaf();
                    if (t instanceof LambdaExpressionTree) deferred=true;
                    if (t instanceof MethodTree || t instanceof ClassTree) break;
                    if (p.getParentPath()==null || !(p.getParentPath().getLeaf() instanceof ClassTree c)) continue;
                    if (t instanceof VariableTree v) {
                        boolean implicit=c.getKind()==Tree.Kind.INTERFACE ||
                            c.getKind()==Tree.Kind.ANNOTATION_TYPE;
                        boolean fixed=v.getModifiers().getFlags().contains(Modifier.STATIC);
                        kind=(fixed || implicit) ? "static_field" : "instance_field";
                        break;
                    }
                    if (t instanceof BlockTree b) {
                        kind=b.isStatic() ? "static_block" : "instance_block";
                        break;
                    }
                }
                if (syntax.put(site,new Context(kind,g.line(u,site),deferred))!=null)
                    throw new IllegalStateException("duplicated tree");
            }
            public Void visitMethodInvocation(MethodInvocationTree t,Void v) {
                add(t); return super.visitMethodInvocation(t,v);
            }
            public Void visitNewClass(NewClassTree t,Void v) {
                add(t); return super.visitNewClass(t,v);
            }
        }.scan(u,null);
    }

    void edge(int to, String label) {
        if (label.equals("argument")) {
            if (active==0) throw new IllegalStateException("argument tag");
            args++; allArgs++;
        }
        if (label.equals("return")) {
            if (active!=to) throw new IllegalStateException("return tag");
            returns++; allReturns++;
        }
    }

    void record(Tree t, int site, int target, Element element, Whole.Method caller, boolean explicit) {
        int group=explicit ? 0 : 1;
        int resolution=target!=0 ? 0 : element instanceof ExecutableElement ? 1 : 2;
        int owner=caller==null ? 0 : 1;
        cells[group][resolution][owner]++;
        Whole.Node n=g.nodes.get(site);
        if (site!=active || !n.op().equals("call") || n.owner()!=(caller==null?0:caller.id))
            throw new IllegalStateException("unmatched invocation");
        Context prior=syntax.get(t);
        boolean repeat=!visited.add(t);
        if (explicit!=(prior!=null && !repeat)) throw new IllegalStateException("syntax partition");
        if (repeat) repeated++;
        if (explicit && n.line()!=prior.line()) throw new IllegalStateException("call line changed");
        if (resolution!=0) return;
        incoming.computeIfAbsent(target,i -> new int[4])[group*2+owner]++;
        if (owner==0) {
            g.outStream.println("IA-site\t"+site+"\t"+group+"\t"+target+"\t"+n.path()+"\t"+
                n.line()+"\t"+(explicit?prior.kind():"unclassified")+"\t"+
                (explicit && prior.deferred()?1:0)+"\t"+args+"\t"+returns);
        }
    }

    void finish() {
        for (int a=0;a<2;a++) for (int b=0;b<3;b++)
            for (int c=0;c<2;c++) g.outStream.println("IA-cell\t"+a+"\t"+b+"\t"+c+"\t"+cells[a][b][c]);
        incoming.forEach((id,n) -> g.outStream.println("IA-target\t"+id+"\t"+n[0]+"\t"+n[1]+"\t"+n[2]+"\t"+n[3]));
        g.outStream.println("IA-counts\t"+syntax.size()+"\t"+allArgs+"\t"+allReturns+"\t"+repeated);
    }
}
