import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;

/** Attribute the receiver independently of the member. Never add a declaration or an edge. */
final class MemberScope extends TreePathScanner<Void,Void> {
    final MissingAccess g;
    record Lookup(String status,VariableTree source) {}
    record Pair(Tree use,VariableTree source,int bit) {}
    final Set<Pair> extra=new HashSet<>();
    final Set<String> topLevel=new HashSet<>();
    final Set<String> namedTypes=new HashSet<>();

    void index(String prefix,ClassTree type) {
        if (type.getSimpleName().length()==0) return;
        String name=prefix+type.getSimpleName();
        namedTypes.add(name);
        for (var member:type.getMembers()) if (member instanceof ClassTree nested) index(name+".",nested);
    }
    final Map<String,Integer> counters=new TreeMap<>();

    MemberScope(MissingAccess graph) {
        g=graph;
        for (var unit:g.units) {
            String prefix=unit.getPackageName()==null ? "" : unit.getPackageName()+".";
            for (var t:unit.getTypeDecls())
                if (t instanceof ClassTree c) {
                    topLevel.add(prefix+c.getSimpleName());
                    index(prefix,c);
                }
        }
    }

    Lookup lookup(MemberSelectTree t) {
        var path=new TreePath(getCurrentPath(),t.getExpression());
        var type=g.trees.getTypeMirror(path);
        if (type==null) return new Lookup("noType",null);
        if (type.getKind()==TypeKind.ERROR) return new Lookup("errorType",null);
        if (!(type instanceof DeclaredType d) || !(d.asElement() instanceof TypeElement e))
            return new Lookup("otherType",null);
        var owner=g.trees.getTree(e);
        if (owner==null) return new Lookup("noSource",null);
        VariableTree match=null;
        for (var member:owner.getMembers()) {
            if (!(member instanceof VariableTree v) || !v.getName().contentEquals(t.getIdentifier())
                || !g.syntax.containsKey(v)) continue;
            if (match!=null) return new Lookup("ambiguous",null);
            match=v;
        }
        if (match==null) return new Lookup("noDirectField",null);
        return new Lookup("directField",match);
    }

    String hint(ExpressionTree expression) {
        if (!(expression instanceof IdentifierTree id)) return "notIdentifier";
        var unit=getCurrentPath().getCompilationUnit();
        Set<String> paths=new HashSet<>();
        for (var imp:unit.getImports()) {
            if (imp.isStatic()) continue;
            String name=imp.getQualifiedIdentifier().toString();
            if (name.endsWith("."+id.getName())) paths.add(name);
        }
        if (paths.size()!=1) return paths.isEmpty() ? "noExactImport" : "ambiguousImport";
        return topLevel.contains(paths.iterator().next()) ? "topLevelPresent" : "topLevelMissing";
    }

    String firstName(ExpressionTree expression) {
        int depth=0;
        while (expression instanceof MemberSelectTree m) {
            expression=m.getExpression();
            depth++;
        }
        String base=hint(expression);
        if (!base.startsWith("topLevel")) return depth+"\t"+base;
        String suffix="."+((IdentifierTree)expression).getName();
        for (var imp:getCurrentPath().getCompilationUnit().getImports()) {
            String name=imp.getQualifiedIdentifier().toString();
            if (!imp.isStatic() && name.endsWith(suffix)) {
                if (namedTypes.contains(name)) return depth+"\tdeclared";
                while (name.contains(".")) {
                    name=name.substring(0,name.lastIndexOf('.'));
                    if (namedTypes.contains(name)) return depth+"\tenclosingDeclared";
                }
                return depth+"\timportWithoutSource";
            }
        }
        throw new IllegalStateException();
    }

    @Override public Void visitMemberSelect(MemberSelectTree t,Void unused) {
        var slot=g.slots.get(t);
        if (slot!=null) {
            var target=lookup(t);
            var use=g.trees.getElement(getCurrentPath());
            var def=use==null ? null : g.declarations.get(use);
            for (int bit:new int[]{MissingAccess.READ,MissingAccess.WRITE}) {
                if ((slot.expected&bit)==0) continue;
                String op=bit==MissingAccess.READ ? "read" : "write";
                String status=target.status();
                String bucket=(slot.seen&bit)==0 ? "absent" : (slot.bound&bit)==0 ? "unbound" : "bound";
                if (target.source()!=null) {
                    if (bucket.equals("bound"))
                        status=def!=null && def.getLeaf()==target.source() ? "agree" : "disagree";
                    else if (bucket.equals("absent")) {
                        if (def!=null && def.getLeaf()!=target.source()) status="conflict";
                        else if (!extra.add(new Pair(t,target.source(),bit))) throw new IllegalStateException();
                    }
                }
                counters.merge(op+"_"+bucket+"_"+status,1,Integer::sum);
                if (bucket.equals("absent"))
                    g.outStream.println("SLOT40FIRST\t"+slot.method+"\t"+op+"\t"+firstName(t.getExpression()));
                if (bucket.equals("absent"))
                    g.outStream.println("SLOT40MEM\t"+slot.method+"\t"+op+"\t"+status+"\t"+
                        t.getExpression().getKind()+"\t"+hint(t.getExpression()));
            }
        }
        return super.visitMemberSelect(t,unused);
    }

    static void collect(MissingAccess graph) {
        MemberScope m=new MemberScope(graph);
        for (var unit:graph.units) m.scan(unit,null);
        for (var e:m.counters.entrySet())
            graph.outStream.println("SLOT40COUNT\t"+e.getKey()+"\t"+e.getValue());
    }
}
