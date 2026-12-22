import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.PrintStream;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;

final class MissingAccess extends VariableCoverage {
    final SlotEvidence audit=new SlotEvidence(this);
    static final int READ=1, WRITE=2;
    static final class Slot {
        final int method;
        final int expected;
        int tried, seen, bound;
        String reason;
        Slot(int method,int expected) {
            this.method=method;
            this.expected=expected;
        }
    }

    final IdentityHashMap<Tree,Slot> slots=new IdentityHashMap<>();
    final Map<Integer,Map<String,String>> locals=new HashMap<>();
    final BitSet withGaps=new BitSet();
    final BitSet withUnboundInitializer=new BitSet();
    record Formal(int method, Tree.Kind parent) {}
    final Map<VariableTree,Formal> parameters=new IdentityHashMap<>();

    MissingAccess(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    @Override void inventory(CompilationUnitTree u, boolean prod) {
        super.inventory(u,prod);
        new TreePathScanner<Void,Void>() {
            int m;
            @Override public Void visitMethod(MethodTree t, Void v) {
                int prev=m;
                m=methodIds.getOrDefault(t,0);
                try {return super.visitMethod(t,v);}
                finally {m=prev;}
            }
            @Override public Void visitClass(ClassTree t, Void v) {
                int prev=m;
                m=0;
                try {return super.visitClass(t,v);}
                finally {m=prev;}
            }
            @Override public Void visitAnnotation(AnnotationTree t, Void v) {return null;}
            @Override public Void visitVariable(VariableTree t, Void v) {
                if ("parameter".equals(syntax.get(t)))
                    parameters.put(t,new Formal(m,getCurrentPath().getParentPath().getLeaf().getKind()));
                if (m>0 && syntax.containsKey(t) && !"field".equals(syntax.get(t)))
                    locals.computeIfAbsent(m,k->new HashMap<>()).merge(t.getName().toString(),
                        syntax.get(t),(a,b)->"multiple");
                return super.visitVariable(t,v);
            }
            void record(ExpressionTree t, String name) {
                if (name.equals("this") || name.equals("super") || name.equals("class")) return;
                TreePath path=getCurrentPath().getParentPath();
                Tree direct=t;
                while (path!=null && path.getLeaf() instanceof ParenthesizedTree) {
                    direct=path.getLeaf();
                    path=path.getParentPath();
                }
                if (path==null) return;
                Tree p=path.getLeaf();
                int expected=READ;
                if (p instanceof AssignmentTree a) {
                    if (a.getVariable()==direct) expected=WRITE;
                } else if (p instanceof CompoundAssignmentTree a) {
                    if (a.getVariable()==direct) expected|=WRITE;
                } else if (p instanceof UnaryTree unary) {
                    switch (unary.getKind()) {
                        case POSTFIX_INCREMENT, POSTFIX_DECREMENT, PREFIX_INCREMENT, PREFIX_DECREMENT -> expected|=WRITE;
                        default -> {}
                    }
                } else if (!(p instanceof ReturnTree || p instanceof ThrowTree || p instanceof BinaryTree ||
                    p instanceof ArrayAccessTree || p instanceof ConditionalExpressionTree ||
                    p instanceof VariableTree variable && variable.getInitializer()==direct ||
                    p instanceof YieldTree yieldTree && yieldTree.getValue()==direct ||
                    p instanceof SwitchTree s && s.getExpression()==direct ||
                    p instanceof SwitchExpressionTree x && x.getExpression()==direct ||
                    p instanceof ForLoopTree loop && loop.getCondition()==direct ||
                    p instanceof EnhancedForLoopTree each && each.getExpression()==direct ||
                    p instanceof WhileLoopTree w && w.getCondition()==direct ||
                    p instanceof DoWhileLoopTree d && d.getCondition()==direct ||
                    p instanceof IfTree cond && cond.getCondition()==direct ||
                    p instanceof TypeCastTree cast && cast.getExpression()==direct ||
                    p instanceof InstanceOfTree test && test.getExpression()==direct ||
                    p instanceof MethodInvocationTree call && call.getArguments().contains(direct) ||
                    p instanceof NewClassTree make && make.getArguments().contains(direct) ||
                    p instanceof NewArrayTree array && (array.getDimensions().contains(direct) ||
                        array.getInitializers()!=null && array.getInitializers().contains(direct)))) return;
                if (slots.putIfAbsent(t,new Slot(m,expected))!=null) count("slotDuplicate");
            }
            @Override public Void visitIdentifier(IdentifierTree t, Void v) {
                record(t,t.getName().toString());
                return super.visitIdentifier(t,v);
            }
            @Override public Void visitMemberSelect(MemberSelectTree t, Void v) {
                record(t,t.getIdentifier().toString());
                return super.visitMemberSelect(t,v);
            }
        }.scan(u,null);
    }

    @Override Integer access(Tree t, boolean write, Integer value) {
        Integer result=super.access(t,write,value);
        Slot s=slots.get(t);
        if (s!=null) {
            s.tried|=write ? WRITE : READ;
            if (result==null) {
                Element e=at(t);
                s.reason=e==null ? "noSymbol" :
                    e.asType().getKind()==TypeKind.ERROR ? "errorType" : e.getKind().name();
            }
        }
        return result;
    }

    @Override int node(Tree t,String op,String name,int decl) {
        int id=super.node(t,op,name,decl);
        if (op.equals("read") || op.equals("write")) {
            audit.original(t,op,decl);
            Slot s=slots.get(t);
            if (s!=null) {
                int bit=op.equals("write") ? WRITE : READ;
                s.seen|=bit;
                if (decl>0) s.bound|=bit;
            } else if (decl==0 && t instanceof VariableTree && current>0) {
                withUnboundInitializer.set(current);
            }
        }
        return id;
    }

    void check(Tree t,Slot s,int bit) {
        if ((s.expected&bit)==0) return;
        String group="slot_"+(bit==WRITE ? "write_" : "read_")+
            (t instanceof IdentifierTree ? "simple_" : "member_");
        count(group+"expected");
        if ((s.seen&bit)!=0) {
            count(group+((s.bound&bit)==0 ? "unbound" : "bound"));
            return;
        }
        count(group+"absent");
        audit.missing(t,s,bit,group);
        String cause=(s.tried&bit)==0 ? "notVisited" : Objects.requireNonNull(s.reason);
        count(group+"cause_"+cause);
        if (s.method==0) {
            count(group+"scope_outside");
            return;
        }
        withGaps.set(s.method);
        String scope="qualified";
        if (t instanceof IdentifierTree id) {
            var names=locals.get(s.method);
            scope=names==null ? "unknown" : names.getOrDefault(id.getName().toString(),"unknown");
        }
        count(group+"scope_"+scope);
        if (withUnboundInitializer.get(s.method)) count(group+"initializer");
    }

    @Override void output() {
        for (var entry:declarations.entrySet())
            if (entry.getKey() instanceof VariableElement) parameters.remove(entry.getValue().getLeaf());
        var noParam=new BitSet();
        for (var f:parameters.values()) {
            count("slotParameter_"+f.parent());
            if (f.method()>0) noParam.set(f.method());
        }
        totals.put("slotParameterMethods",(long)noParam.cardinality());
        for (int i=noParam.nextSetBit(1);i>=0;i=noParam.nextSetBit(i+1))
            outStream.println("U\t3\t"+i);
        parameters.clear();
        audit.normalize();
        for (var unit:units) audit.scan(unit,null);
        for (var entry:slots.entrySet()) {
            check(entry.getKey(),entry.getValue(),READ);
            check(entry.getKey(),entry.getValue(),WRITE);
        }
        totals.put("slotMethods",(long)withGaps.cardinality());
        noParam.and(withGaps);
        totals.put("slotParameterGaps",(long)noParam.cardinality());
        totals.put("slotInitializerMethods",(long)withUnboundInitializer.cardinality());
        for (int i=withGaps.nextSetBit(1);i>=0;i=withGaps.nextSetBit(i+1))
            outStream.println("U\t1\t"+i);
        withGaps.and(withUnboundInitializer);
        totals.put("slotBothMethods",(long)withGaps.cardinality());
        audit.finish();
        slots.clear();
        locals.clear();
        super.output();
    }
}
