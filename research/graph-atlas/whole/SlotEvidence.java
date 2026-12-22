import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;

/** A second, read-only visitor. It must not issue graph nodes or infer symbols from spelling. */
final class SlotEvidence extends TreePathScanner<Void,Void> {
    final MissingAccess graph;
    final BitSet source = new BitSet(), wrappers = new BitSet();
    final BitSet read = new BitSet(), write = new BitSet();
    final Map<Tree,Integer> wrapped = new IdentityHashMap<>(), wrappedBound = new IdentityHashMap<>();
    final Map<Tree,String> evidence = new IdentityHashMap<>();
    final Map<Tree,Tree.Kind> parents = new IdentityHashMap<>();
    record Operation(Tree tree, int bit, int method, VariableTree declaration) {}
    final Set<Operation> supplemental = new HashSet<>();

    SlotEvidence(MissingAccess graph) {this.graph=graph;}

    void original(Tree t,String op,int decl) {
        if (!(t instanceof ParenthesizedTree)) return;
        while (t instanceof ParenthesizedTree p) t=p.getExpression();
        var s=graph.slots.get(t);
        if (s==null) return;
        int bit=op.equals("write") ? MissingAccess.WRITE : MissingAccess.READ;
        // Attributes belong to this exact inner expression, never to another use of the name.
        if ((s.expected&bit)==0) return;
        wrapped.merge(t,bit,(a,b)->a|b);
        if (decl>0) wrappedBound.merge(t,bit,(a,b)->a|b);
    }

    void normalize() {
        for (var entry:wrapped.entrySet()) {
            Tree t=entry.getKey();
            var s=graph.slots.get(t);
            for (int bit:new int[]{MissingAccess.READ,MissingAccess.WRITE}) {
                if ((entry.getValue()&bit)==0 || (s.seen&bit)!=0) continue;
                s.seen|=bit;
                s.bound|=wrappedBound.getOrDefault(t,0)&bit;
                String prefix="slot_"+(bit==MissingAccess.WRITE ? "write_" : "read_")+
                        (t instanceof IdentifierTree ? "simple_" : "member_");
                graph.count(prefix+((s.bound&bit)==0 ? "wrapperUnbound" : "wrapperBound"));
                if (s.method>0) wrappers.set(s.method);
            }
        }
        wrapped.clear();
        wrappedBound.clear();
    }

    void inspect(Tree t) {
        var s=graph.slots.get(t);
        if (s==null || (s.seen&s.expected)==s.expected || evidence.containsKey(t)) return;
        TreePath use=getCurrentPath(), up=use.getParentPath();
        while (up!=null && up.getLeaf() instanceof ParenthesizedTree) up=up.getParentPath();
        if (up!=null) parents.put(t,up.getLeaf().getKind());
        Element e=graph.trees.getElement(use);
        if (!(e instanceof VariableElement)) {
            evidence.put(t,e==null ? "noSymbol" : e.asType().getKind()==TypeKind.ERROR ? "errorType" : "notVariable");
            return;
        }
        TreePath def=graph.declarations.get(e);
        if (def==null || !(def.getLeaf() instanceof VariableTree v) || !graph.syntax.containsKey(v)) {
            evidence.put(t,"noSource");
            return;
        }
        if (e.asType().getKind()==TypeKind.ERROR || graph.position(use.getCompilationUnit(),t)<0
            || graph.position(def.getCompilationUnit(),v)<0
            || graph.trees.getSourcePositions().getEndPosition(def.getCompilationUnit(),v)<0) {
            evidence.put(t,"uncertain");
            return;
        }
        Integer id=graph.symbols.get(e);
        if (id==null || id<=0 || !graph.nodes.get(id).op().equals(graph.kind(e))) {
            evidence.put(t,"noDeclarationNode");
            return;
        }
        evidence.put(t,"source");
        for (int bit:new int[]{MissingAccess.READ,MissingAccess.WRITE}) {
            if ((s.expected&bit)==0 || (s.seen&bit)!=0) continue;
            if (!supplemental.add(new Operation(t,bit,s.method,v))) throw new IllegalStateException("duplicate");
            graph.count("slotSource_"+(bit==MissingAccess.WRITE ? "write_" : "read_")+graph.syntax.get(v));
        }
    }

    @Override public Void visitIdentifier(IdentifierTree t,Void v) {
        inspect(t);
        return null;
    }
    @Override public Void visitMemberSelect(MemberSelectTree t,Void v) {
        inspect(t);
        return super.visitMemberSelect(t,v);
    }

    void missing(Tree t,MissingAccess.Slot s,int bit,String group) {
        String status=evidence.getOrDefault(t,"notRetained");
        graph.count(group+"proof_"+status);
        String parent=parents.containsKey(t)? parents.get(t).name():"notRetained";
        graph.count(group+"parent_"+parent);
        if (status.equals("source")) graph.count(group+"confirmed_"+parent);
        if (s.method==0) return;
        if (status.equals("source")) source.set(s.method);
        (bit==MissingAccess.WRITE ? write : read).set(s.method);
    }

    void send(String name, int tag, BitSet values) {
        graph.totals.put("slot"+name+"Methods",(long)values.cardinality());
        for (int i=values.nextSetBit(1);i>=0;i=values.nextSetBit(i+1))
            graph.outStream.println("U\t"+tag+"\t"+i);
    }

    void finish() {
        graph.totals.put("slotRecovered",(long)supplemental.size());
        send("Recovered",4,source);
        send("Wrapper",5,wrappers);
        send("ReadGap",6,read);
        send("WriteGap",7,write);
        wrapped.clear();
        evidence.clear();
        parents.clear();
        supplemental.clear();
    }
}
