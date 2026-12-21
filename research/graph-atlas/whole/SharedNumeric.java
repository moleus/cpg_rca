import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;

/** Additional shared-type alternatives. Resolution of the parse call stays in LineDiagnostics. */
final class SharedNumeric {
    static ExpressionTree bare(ExpressionTree e) {
        while(e instanceof ParenthesizedTree p) e=p.getExpression();
        return e;
    }
    static boolean alternatives(ExpressionTree t, Map<String,Set<String>> out) {
        t=bare(t);
        if(t instanceof BinaryTree x && x.getKind()==Tree.Kind.CONDITIONAL_OR)
            return alternatives(x.getLeftOperand(),out) && alternatives(x.getRightOperand(),out);
        ExpressionTree a,b;
        if(t instanceof BinaryTree x && x.getKind()==Tree.Kind.EQUAL_TO) {
            a=x.getLeftOperand(); b=x.getRightOperand();
        } else if(t instanceof MethodInvocationTree c && c.getMethodSelect() instanceof MemberSelectTree m
                && m.getIdentifier().contentEquals("equals") && c.getArguments().size()==1) {
            a=m.getExpression(); b=c.getArguments().getFirst();
        } else return false;
        String tag=LineDiagnostics.equalType(t);
        if(tag.isEmpty()) return false;
        String operand=bare(LineDiagnostics.tag(a).isEmpty()?a:b).toString();
        out.computeIfAbsent(operand,k->new TreeSet<>()).add(tag);
        return true;
    }
    static Set<String> grouped(CaseTree c,Tree parent) {
        var labels=new TreeSet<String>();
        if(!(parent instanceof SwitchTree s)) return labels;
        var cases=s.getCases();
        for(int i=cases.indexOf(c);i>=0;i--) {
            var arm=cases.get(i);
            if(arm!=c && (arm.getStatements()==null || !arm.getStatements().isEmpty())) break;
            if(arm.getExpressions().isEmpty()) return Set.of();
            for(var e:arm.getExpressions()) {
                String name=LineDiagnostics.tag(e);
                if(name.isEmpty()) return Set.of();
                labels.add(name);
            }
        }
        return labels;
    }
    static boolean hasType(ExpressionTree condition) {
        boolean[] found={false};
        new TreeScanner<Void,Void>() {
            public Void scan(Tree t,Void v) {
                if(t instanceof ExpressionTree x && !LineDiagnostics.tag(x).isEmpty()) found[0]=true;
                return super.scan(t,v);
            }
        }.scan(condition,null);
        return found[0];
    }
    static void visit(LineDiagnostics d, TreePath node, int id, String actual) {
        Set<String> tags=null;
        int line=0;
        for(var q=node.getParentPath();q!=null && q.getLeaf()!=d.methods.get(id).getLeaf();q=q.getParentPath()) {
            var parent=q.getParentPath();
            Tree up=parent.getLeaf();
            Set<String> labels;
            if(up instanceof IfTree cond) {
                if(cond.getElseStatement()==q.getLeaf() && q.getLeaf() instanceof IfTree) continue;
                if(!hasType(cond.getCondition())) continue;
                var all=new HashMap<String,Set<String>>();
                if(cond.getThenStatement()!=q.getLeaf() || !alternatives(cond.getCondition(),all)
                        || all.size()!=1) {d.count("ambiguousBranch");return;}
                labels=all.values().iterator().next();
            } else if(up instanceof CaseTree c) labels=grouped(c,parent.getParentPath().getLeaf());
            else if(up instanceof ConditionalExpressionTree) return;
            else continue;
            if(tags!=null || labels.size()<2) {d.count("ambiguousBranch");return;}
            tags=labels;
            line=d.line(parent);
        }
        if(tags==null || !tags.contains(actual)) return;
        d.count("typedBranch");
        for(String expected:tags) if(!actual.equals(expected))
            for(String kind:List.of("numeric","swapped")) {
                String key=kind.equals("numeric")?actual+":"+expected:expected+":"+actual;
                if(d.pairs.contains(key))
                    d.mark(kind,id,0,d.line(node),line,d.TYPES.indexOf(actual)+1,d.TYPES.indexOf(expected)+1);
            }
    }
}
