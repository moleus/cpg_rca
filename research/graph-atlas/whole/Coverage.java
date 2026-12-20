import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.PrintStream;
import java.util.*;

final class Coverage extends Whole {
    String branch;
    final List<CompilationUnitTree> units = new ArrayList<>();

    Coverage(Trees t, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(t, s, out, dump);
    }

    @Override public Integer visitCompilationUnit(CompilationUnitTree t, Void v) {
        units.add(t);
        return super.visitCompilationUnit(t,v);
    }

    Integer recover(Tree t, String label) {
        String previous=branch;
        if (previous==null) branch=label;
        try {return scan(t,null);} finally {branch=previous;}
    }

    @Override Integer invoke(Tree t, List<? extends ExpressionTree> args, String name) {
        if (branch!=null && explicitCalls.contains(t)) {
            count(branch);
            // Use the same attribution test as Whole.invoke for this exact input tree.
            var e=at(t);
            count(methodElements.getOrDefault(e,0)!=0 ? "recoveredSource"
                  : e instanceof javax.lang.model.element.ExecutableElement
                  ? "recoveredOther" : "recoveredUncertain");
            if (t instanceof NewClassTree) count("recoveredNew");
            else if (t instanceof MethodInvocationTree) count("recoveredInvocation");
            else throw new IllegalStateException("unknown call kind "+t.getKind());
            if (current!=0) count("rescuedInMethod");
        }
        return super.invoke(t,args,name);
    }

    @Override public Integer visitVariable(VariableTree t, Void v) {
        if (at(t)!=null) return super.visitVariable(t,v);
        count("unattributedVariable");
        if (t.getInitializer()==null) return null;
        count("unattributedInitializer");
        var value=recover(t.getInitializer(),"fromInitializer");
        int id=node(t,"write",t.getName().toString(),0);
        edge(value,id,"assign");
        control(id);
        return id;
    }

    @Override public Integer visitNewClass(NewClassTree t, Void v) {
        if (t.getEnclosingExpression()==null) return super.visitNewClass(t,v);
        Integer outer=recover(t.getEnclosingExpression(),"fromOuter");
        Integer call=super.visitNewClass(t,v);
        edge(outer,call,"receiver");
        return call;
    }

    @Override public Integer visitAssignment(AssignmentTree t, Void v) {
        ExpressionTree dest=t.getVariable();
        if (!(dest instanceof ParenthesizedTree)) return super.visitAssignment(t,v);
        while (dest instanceof ParenthesizedTree p) dest=p.getExpression();
        if (dest instanceof MemberSelectTree m) recover(m.getExpression(),"fromLhs");
        if (dest instanceof ArrayAccessTree a) {
            recover(a.getExpression(),"fromLhs");
            recover(a.getIndex(),"fromLhs");
        }
        return super.visitAssignment(t,v);
    }

    @Override void output() {
        if (!explicitCalls.isEmpty()) {
            Set<Tree> attached=Collections.newSetFromMap(new IdentityHashMap<>());
            new TreeScanner<Void,Void>() {
                @Override public Void scan(Tree t, Void v) {
                    if (explicitCalls.contains(t)) attached.add(t);
                    return super.scan(t,v);
                }
            }.scan(units,null);
            totals.put("stillAttached",(long)attached.size());
            totals.put("detached",(long)(explicitCalls.size()-attached.size()));
        }
        super.output();
    }
}
