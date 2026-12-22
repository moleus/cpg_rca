import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;
import javax.lang.model.element.*;

/** Separate diagnostic only. Never change javac bindings, graph edges or model scores. */
final class SlotLexical extends TreePathScanner<Void,Void> {
    final MissingAccess g;
    record Match(VariableTree variable,String kind) {}
    record Pair(Tree use,VariableTree declaration,int direction,int method) {}
    final Set<Pair> inferred=new HashSet<>();
    final Map<String,BitSet> owners=new TreeMap<>();
    SlotLexical(MissingAccess graph) {g=graph;}

    Match named(List<? extends VariableTree> vars,String name,String kind) {
        for (var v:vars) if (v.getName().contentEquals(name)) return new Match(v,kind);
        return null;
    }

    Match candidate(TreePath path,int method,String name) {
        var declarations=g.locals.get(method);
        if (declarations==null || !declarations.containsKey(name) || declarations.get(name).equals("multiple")) return null;
        Tree child=path.getLeaf();
        for (TreePath p=path.getParentPath();p!=null;p=p.getParentPath()) {
            Tree t=p.getLeaf();
            if (t instanceof ClassTree) return null;
            if (t instanceof MethodTree m)
                return child==m.getBody() && g.methodIds.getOrDefault(m,0)==method
                    ? named(m.getParameters(),name,"method") : null;
            if (t instanceof LambdaExpressionTree l)
                return child==l.getBody() ? named(l.getParameters(),name,"lambda") : null;
            if (t instanceof CatchTree c && child==c.getBlock() && c.getParameter().getName().contentEquals(name))
                return new Match(c.getParameter(),"catch");
            if (t instanceof EnhancedForLoopTree f && child==f.getStatement()
                    && f.getVariable().getName().contentEquals(name))
                return new Match(f.getVariable(),"enhanced");
            if (t instanceof BlockTree b) {
                for (var before:b.getStatements()) {
                    if (before==child) break;
                    if (before instanceof VariableTree v && v.getName().contentEquals(name))
                        return new Match(v,"block");
                }
            }
            child=t;
        }
        return null;
    }

    void mark(String category,int method) {
        owners.computeIfAbsent(category,k->new BitSet()).set(method);
    }

    @Override public Void visitIdentifier(IdentifierTree t,Void unused) {
        var s=g.slots.get(t);
        if (s==null || s.method==0) return null;
        var match=candidate(getCurrentPath(),s.method,t.getName().toString());
        if (match==null) return null;
        var v=match.variable();
        var unit=getCurrentPath().getCompilationUnit();
        long end=g.trees.getSourcePositions().getEndPosition(unit,v);
        if (!g.syntax.containsKey(v) || end<0 || g.position(unit,v)<0 || g.position(unit,t)<end) return null;
        Element e=g.trees.getElement(getCurrentPath());
        TreePath found=e==null ? null : g.declarations.get(e);
        for (int bit:new int[]{MissingAccess.READ,MissingAccess.WRITE}) {
            if ((s.expected&bit)==0) continue;
            String name=bit==MissingAccess.WRITE ? "write" : "read";
            if ((s.bound&bit)!=0) {
                g.count("lexicalCheck_"+(found!=null && found.getLeaf()==v ? "agree" : "disagree")+"_"+name);
                continue;
            }
            if ((s.seen&bit)!=0) {
                g.count("lexicalExternal_"+name);
                continue;
            }
            if (found!=null && found.getLeaf()!=v) {
                g.count("lexicalRejected_"+name);
                continue;
            }
            if (!inferred.add(new Pair(t,v,bit,s.method))) throw new IllegalStateException("duplicated occurrence");
            g.count("lexicalCandidate_"+name+"_"+match.kind());
            mark("All",s.method);
            mark(bit==MissingAccess.WRITE ? "Write" : "Read",s.method);
            if (g.parameters.containsKey(v)) {
                g.count("lexicalFormal_"+name);
                mark("Formal",s.method);
            }
        }
        return null;
    }

    static void collect(MissingAccess graph) {
        SlotLexical pass=new SlotLexical(graph);
        for (var u:graph.units) pass.scan(u,null);
        graph.totals.put("lexicalCandidates",(long)pass.inferred.size());
        // Emit anonymous locations for all in-method gaps before consulting any edits.
        Map<Tree,Integer> possible=new IdentityHashMap<>();
        for (Pair p:pass.inferred) possible.merge(p.use(),p.direction(),(a,b)->a|b);
        for (var entry:graph.slots.entrySet()) {
            Tree t=entry.getKey();
            var slot=entry.getValue();
            if (slot.method==0) continue;
            for (int bit:new int[]{MissingAccess.READ,MissingAccess.WRITE}) {
                if ((slot.expected&bit)==0 || (slot.seen&bit)!=0) continue;
                String op=bit==MissingAccess.WRITE ? "write" : "read";
                String form=t instanceof IdentifierTree ? "simple" : "member";
                String reason=graph.audit.evidence.getOrDefault(t,"notRetained");
                var parent=graph.audit.parents.get(t);
                int inferred=(possible.getOrDefault(t,0)&bit)==0 ? 0 : 1;
                graph.outStream.println("SLOT40USE\t"+slot.method+"\t"+op+"\t"+form+"\t"+reason+"\t"+
                    (parent==null ? "notRetained" : parent.name())+"\t"+inferred);
            }
        }
        for (var entry:pass.owners.entrySet()) {
            var set=entry.getValue();
            for (int i=set.nextSetBit(1);i>=0;i=set.nextSetBit(i+1))
                graph.outStream.println("SLOT40OWNER\t"+entry.getKey()+"\t"+i);
        }
    }
}
