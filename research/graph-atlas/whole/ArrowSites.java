import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.*;

/** A read-only identity ledger. Loaded only by the disposable copy of Whole. */
final class ArrowSites {
    record Site(String file, long start, long end, long line, long column, String kind, int owner) {}
    final Map<Tree,Site> before = new IdentityHashMap<>();
    final Set<Tree> entered = Collections.newSetFromMap(new IdentityHashMap<>());

    static void check(boolean ok) {
        if (!ok) throw new IllegalStateException("Arrow site reconciliation");
    }

    static Site site(Whole graph, TreePath path) {
        var u = path.getCompilationUnit();
        var leaf = path.getLeaf();
        long start = graph.position(u, leaf);
        long end = graph.trees.getSourcePositions().getEndPosition(u, leaf);
        long line = start < 0 ? 0 : u.getLineMap().getLineNumber(start);
        long col = start < 0 ? 0 : u.getLineMap().getColumnNumber(start);
        int owner = 0;
        for (Tree t : path) if (t instanceof MethodTree m) {
            owner = graph.methodIds.getOrDefault(m, 0);
            break;
        }
        return new Site(u.getSourceFile().getName(), start, end, line, col, leaf.getKind().name(), owner);
    }

    static Map<Tree,Site> inventory(Whole graph, List<CompilationUnitTree> units,
                                    Map<Tree,TreePath> paths) {
        var sites = new IdentityHashMap<Tree,Site>();
        var scanner = new TreePathScanner<Void,Void>() {
            void add(Tree t) {
                var p = getCurrentPath();
                var s = site(graph, p);
                Site old = sites.put(t, s);
                check(old == null || old.equals(s));
                if (paths != null && graph.explicitCalls.contains(t)) paths.put(t, p);
            }
            public Void visitMethodInvocation(MethodInvocationTree t, Void v) {
                add(t);
                return super.visitMethodInvocation(t, v);
            }
            public Void visitNewClass(NewClassTree t, Void v) {
                add(t);
                return super.visitNewClass(t, v);
            }
        };
        for (var unit : units) scanner.scan(unit, null);
        return sites;
    }

    void freeze(Whole graph, List<CompilationUnitTree> units) {
        before.putAll(inventory(graph, units, null));
        check(before.keySet().equals(graph.explicitCalls));
        check(before.size() == graph.inventory.values().stream().mapToInt(row -> row[2]).sum());
    }

    void compare(Whole graph, List<CompilationUnitTree> units) {
        var paths = new IdentityHashMap<Tree,TreePath>();
        var after = inventory(graph, units, paths);
        var original = before.keySet().stream().filter(after::containsKey).count();
        check(graph.explicitCalls.size() == 1);
        Tree t = graph.explicitCalls.iterator().next();
        var s = before.get(t);
        check(s != null);
        long atStart = 0, sameSpan = 0, other = 0;
        for (var e : after.entrySet()) {
            var a = e.getValue();
            if (!a.file.equals(s.file) || a.start != s.start) continue;
            atStart++;
            if (a.end == s.end && a.kind.equals(s.kind)) {
                sameSpan++;
                if (e.getKey() != t) other++;
            }
        }
        var ancestry = new StringJoiner("/");
        String nearest = "NONE", skipped = "NONE", branch = "NONE";
        Tree child = null;
        if (paths.containsKey(t)) {
            for (Tree parent : paths.get(t)) {
                ancestry.add(parent.getKind().name());
                if (nearest.equals("NONE")) {
                    if (entered.contains(parent)) {
                        nearest = parent.getKind().name();
                        if (parent instanceof AssignmentTree a)
                            branch = child == a.getVariable() ? "lhs" : child == a.getExpression() ? "rhs" : "other";
                    }
                    else skipped = parent.getKind().name();
                }
                child = parent;
            }
        }
        graph.outStream.println(String.join("\t", "ARROWSITE", s.file, ""+s.start, ""+s.end,
            ""+s.line, ""+s.column, s.kind, ""+s.owner, ""+before.size(), ""+after.size(),
            ""+original, ""+(after.containsKey(t)?1:0), ""+(s.equals(after.get(t))?1:0),
            ""+atStart, ""+sameSpan, ""+other, ""+(entered.contains(t)?1:0), nearest, skipped,
            ancestry.toString(), branch));
    }
}
