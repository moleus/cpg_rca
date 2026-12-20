import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.PrintStream;
import java.util.*;
import javax.lang.model.element.*;

final class VariableCoverage extends Coverage {
    final Map<VariableTree,String> syntax=new IdentityHashMap<>();
    final LoopLinks loops=new LoopLinks(this);

    VariableCoverage(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    @Override void inventory(CompilationUnitTree u, boolean prod) {
        super.inventory(u,prod);
        new TreePathScanner<Void,Void>() {
            @Override public Void visitVariable(VariableTree t, Void v) {
                Tree parent=getCurrentPath().getParentPath().getLeaf();
                String scope;
                if (parent instanceof ClassTree) scope="field";
                else if (parent instanceof MethodTree || parent instanceof LambdaExpressionTree ||
                         parent instanceof CatchTree) scope="parameter";
                else scope="local";
                if (syntax.put(t,scope)!=null) count("varRepeatedSyntax");
                return super.visitVariable(t,v);
            }
        }.scan(u,null);
    }

    @Override public Integer scan(Tree t, Void v) {
        if (t==null || getCurrentPath()==null || !loops.body(getCurrentPath().getLeaf(),t))
            return super.scan(t,v);
        int before=next;
        var entry=new IdentityHashMap<>(definitions);
        Integer result=super.scan(t,v);
        loops.finish(before,entry);
        return result;
    }

    @Override void output() {
        loops.report();
        var bound=new IdentityHashMap<VariableTree,VariableElement>();
        var multiple=Collections.newSetFromMap(new IdentityHashMap<VariableTree,Boolean>());
        for (var entry:declarations.entrySet()) {
            if (entry.getValue().getLeaf() instanceof VariableTree t &&
                entry.getKey() instanceof VariableElement e && bound.put(t,e)!=null) multiple.add(t);
        }
        var matched=new BitSet();
        totals.put("varSyntax",(long)syntax.size());
        for (var entry:syntax.entrySet()) {
            var t=entry.getKey();
            String key="var_"+entry.getValue()+"_";
            count(key+"syntax");
            var e=bound.get(t);
            if (multiple.contains(t)) count(key+"ambiguous");
            else if (e==null) count(key+"unbound");
            else if (!symbols.containsKey(e)) count(key+"missing");
            else {
                int id=symbols.get(e);
                if (id<=0 || matched.get(id) || !nodes.get(id).op().equals(kind(e)))
                    throw new IllegalStateException("invalid variable node");
                matched.set(id);
                count(key+"mapped");
                count("varMapped_"+kind(e));
            }
        }
        for (int id=1; id<nodes.size(); id++) {
            var node=nodes.get(id);
            switch (node.op()) {
                case "static", "instance", "parameter", "local" -> {
                    if (!matched.get(id)) count("varExtra_"+node.op());
                }
                case "read", "write" -> {
                    if (node.decl()==0) count("varUnbound_"+node.op());
                    else count("varAccess_"+nodes.get(node.decl()).op()+"_"+node.op());
                }
            }
        }
        super.output();
    }
}
