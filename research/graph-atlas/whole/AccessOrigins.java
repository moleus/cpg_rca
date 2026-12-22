import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.PrintStream;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;

final class AccessOrigins extends VariableCoverage {
    static final class Touch {
        int reader, writer, reads, writes;
        void add(boolean write,int method) {
            if (write) writes++; else reads++;
            if (method==0) return;
            if (write) writer=writer==0 || writer==method ? method : -1;
            else reader=reader==0 || reader==method ? method : -1;
        }
    }
    final Map<VariableElement,Touch> touches=new IdentityHashMap<>();
    final Set<Element> owners=Collections.newSetFromMap(new IdentityHashMap<>());

    AccessOrigins(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    @Override void bindMethods() {
        super.bindMethods();
        for (var e:declarations.keySet()) owners.add(e.getEnclosingElement());
    }

    String origin(VariableElement e) {
        Element owner=e.getEnclosingElement();
        if (owner==null) return "noOwner";
        if (owners.contains(owner) || declarations.containsKey(owner)) return "indexedOwner";
        if (owner.asType().getKind()==TypeKind.ERROR) return "errorOwner";
        for (Element p=owner;p!=null;p=p.getEnclosingElement()) {
            if (p instanceof ModuleElement m && !m.isUnnamed()) {
                String module=m.getQualifiedName().toString();
                if (module.startsWith("java.") || module.startsWith("jdk.")) return "jdk";
                return "namedModule";
            }
        }
        return "other";
    }

    @Override int node(Tree t,String op,String name,int decl) {
        int id=super.node(t,op,name,decl);
        if (decl!=0 || !(op.equals("read") || op.equals("write"))) return id;
        String group="origin_"+op+"_";
        if (t instanceof VariableTree && at(t)==null) {
            count(group+"initializer_"+syntax.getOrDefault(t,"other"));
            return id;
        }
        if (!(at(t) instanceof VariableElement e) || declarations.containsKey(e))
            throw new IllegalStateException("unknown access producer");
        var touch=touches.computeIfAbsent(e,k->new Touch());
        touch.add(op.equals("write"),current);
        count(group+kind(e)+"_"+origin(e)+"_"+(e.asType().getKind()==TypeKind.ERROR?"error":"typed")+"_"+
              t.getKind()+"_"+getCurrentPath().getLeaf().getKind());
        return id;
    }

    @Override void output() {
        for (var item:touches.entrySet()) {
            var a=item.getValue();
            String overlap=a.reader!=0 && a.writer!=0 && (a.reader!=a.writer || a.reader<0)
                ? "cross" : a.reads>0 && a.writes>0 ? "both" : a.writes>0 ? "write" : "read";
            String group="touch_"+kind(item.getKey())+"_"+origin(item.getKey())+"_"+overlap+"_";
            count(group+"symbols");
            totals.merge(group+"reads",(long)a.reads,Long::sum);
            totals.merge(group+"writes",(long)a.writes,Long::sum);
        }
        for (var entry:symbols.entrySet()) {
            var e=entry.getKey();
            if (!(e instanceof VariableElement) || !nodes.get(entry.getValue()).op().equals("parameter")) continue;
            var path=declarations.get(e);
            if (path!=null && syntax.containsKey(path.getLeaf())) continue;
            var owner=e.getEnclosingElement();
            String parent=path==null ? "fallback" : path.getParentPath().getLeaf().getKind().toString();
            String end=path!=null && trees.getSourcePositions().getEndPosition(
                path.getCompilationUnit(),path.getLeaf())>=0 ? "end" : "noEnd";
            count("extraParameter_"+(owner==null?"unknown":owner.getKind())+"_"+parent+"_"+end);
        }
        touches.clear();
        owners.clear();
        super.output();
    }
}
