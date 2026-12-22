import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;

final class Inventory77 {
    final ArrowSites probe = new ArrowSites();
    final Map<Tree,String> recovered = new IdentityHashMap<>();

    void record(Tree t, String branch, int target, boolean executable) {
        String kind = target != 0 ? "Source" : executable ? "Other" : "Uncertain";
        ArrowSites.check(recovered.put(t, branch + "\t" + kind + "\t" + target) == null);
    }

    void emit(Whole g, List<CompilationUnitTree> units) {
        var paths = new IdentityHashMap<Tree,TreePath>();
        var after = ArrowSites.inventory(g, units, paths);
        Set<Tree> sites = Collections.newSetFromMap(new IdentityHashMap<>());
        sites.addAll(g.explicitCalls);
        sites.addAll(recovered.keySet());
        ArrowSites.check(sites.size() == g.explicitCalls.size() + recovered.size());
        for (Tree t : sites) {
            var s = Objects.requireNonNull(probe.before.get(t));
            var ancestry = new StringJoiner("/");
            String assignment = "none";
            Tree child = null;
            if (paths.containsKey(t)) for (Tree p : paths.get(t)) {
                ancestry.add(p.getKind().name());
                if (p instanceof AssignmentTree a && assignment.equals("none"))
                    assignment = child == a.getVariable() ? "lhs" : child == a.getExpression() ? "rhs" : "other";
                child = p;
            }
            g.outStream.println(String.join("\t", "M77", s.file(), ""+s.start(), ""+s.end(),
                ""+s.line(), ""+s.column(), s.kind(), ""+s.owner(), after.containsKey(t)?"1":"0",
                s.equals(after.get(t))?"1":"0", ancestry.toString(), assignment,
                recovered.getOrDefault(t, "missing\tunknown\t0")));
        }
    }
}
