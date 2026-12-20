import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.PrintStream;
import java.nio.file.*;
import java.util.*;
import javax.lang.model.element.ExecutableElement;
import javax.tools.JavaFileObject;
import javax.tools.Diagnostic;

final class OrderProbe extends Coverage {
    final Map<String,Set<String>> paths=new TreeMap<>();
    final Set<String> conflicts=new TreeSet<>();
    final boolean allSites="1".equals(System.getenv("ATLAS_ORDER_ALL"));

    OrderProbe(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    static void reorder(List<JavaFileObject> units) throws Exception {
        var file=System.getenv("WHOLE_SWAP");
        if (file==null) return;
        Map<String,Integer> index=new HashMap<>();
        for (int i=0;i<units.size();i++) index.put(units.get(i).getName(),i);
        Set<String> used=new HashSet<>();
        for (String line:Files.readAllLines(Path.of(file))) {
            var group=line.split("\t");
            var slots=new ArrayList<Integer>();
            for (String path:group) {
                if (!used.add(path)) throw new IllegalStateException(path);
                slots.add(index.get(path));
            }
            Collections.sort(slots);
            for (int i=0;i<slots.size()/2;i++)
                Collections.swap(units,slots.get(i),slots.get(slots.size()-1-i));
        }
    }

    @Override void inventory(CompilationUnitTree u, boolean prod) {
        super.inventory(u,prod);
        for (Tree t:u.getTypeDecls()) if (t instanceof ClassTree c) {
            String name=(u.getPackageName()==null?"":u.getPackageName()+".")+c.getSimpleName();
            paths.computeIfAbsent(name,x->new TreeSet<>()).add(u.getSourceFile().getName());
        }
    }

    @Override void bindMethods() {
        super.bindMethods();
        paths.forEach((name,group)->{
            if (group.size()>1) {
                conflicts.addAll(group);
                outStream.println("YX\t"+name+"\t"+String.join("\t",group));
            }
        });
        var bound=new HashSet<>(methodElements.values());
        for (var pair:methodIds.entrySet()) {
            int id=pair.getValue();
            if (bound.contains(id)) continue;
            var m=methods.get(id);
            outStream.println("YM\t"+m.key.path()+"\t"+m.key.lo()+"\t"+m.key.hi()+"\t"+m.key.name());
        }
    }

    long siteEnd(Tree t) {
        var positions=trees.getSourcePositions();
        long end=positions.getEndPosition(unit,t);
        if (end!=Diagnostic.NOPOS) return end;
        // A bare enum constant has a constructor node with no closing token.
        // Match by identity to its own declaration, even in an unattributed class.
        var parent=getCurrentPath().getParentPath();
        if (t instanceof NewClassTree n && n.getArguments().isEmpty()
            && n.getClassBody()==null && parent.getLeaf() instanceof VariableTree v
            && v.getInitializer()==t && parent.getParentPath().getLeaf().getKind()==Tree.Kind.ENUM
            && position(unit,v)>=0 && position(unit,v)<=position(unit,t)) {
            long limit=positions.getEndPosition(unit,v);
            if (limit>position(unit,t)) {
                count("orderEnumEnd");
                return limit;
            }
        }
        throw new IllegalStateException("no call end "+unit.getSourceFile().getName()+":"+position(unit,t));
    }

    @Override Integer invoke(Tree t,List<? extends ExpressionTree> args,String name) {
        if (explicitCalls.contains(t)) {
            var file=unit.getSourceFile().getName();
            var e=at(t);
            var id=methodElements.getOrDefault(e,0);
            var target=id==0?null:methods.get(id).key;
            if (allSites || branch!=null || conflicts.contains(file) || (target!=null && conflicts.contains(target.path()))) {
                var end=siteEnd(t);
                var binding=target!=null?target.toString():(e instanceof ExecutableElement?"other":"unknown");
                outStream.println("YC\t"+file+"\t"+position(unit,t)+"\t"+end+"\t"+t.getKind()
                    +"\t"+(branch==null?"normal":branch)+"\t"+binding);
            }
        }
        return super.invoke(t,args,name);
    }
}
