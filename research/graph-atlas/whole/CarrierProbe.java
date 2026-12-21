import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.lang.model.element.*;

/** Post-evaluation observer. Leaves Whole's graph, digests and original searches intact. */
final class CarrierProbe extends VariableCoverage {
    record Action(String family, int owner, int decl, int event, int value, long offset) {}
    private final List<Action> writes = new ArrayList<>(), reads = new ArrayList<>();
    private final Set<Integer> rebound = new HashSet<>();
    private final Edges supplemental = new Edges();
    private int site, arraySite;
    private Tree firstArg;
    private int firstId;

    @Override public Integer scan(Tree t, Void v) {
        Integer id = super.scan(t,v);
        if (dump && t != null && t == firstArg && id != null) firstId = id;
        return id;
    }
    private static final Set<String> LIST = Set.of("java.util.Collection", "java.util.List",
        "java.util.Vector", "java.util.ArrayList", "java.util.LinkedList");
    private static final Set<String> BUFFER = Set.of("java.lang.StringBuffer", "java.lang.StringBuilder");

    CarrierProbe(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees, s, out, dump);
    }

    private long end(Tree t) { return trees.getSourcePositions().getEndPosition(unit, t); }

    private int uniqueInput(int target, String label) {
        int found = 0;
        for (int e = rev.first(target); e != 0; e = rev.link[e]) {
            if (label.equals(rev.rel[e])) {
                if (found != 0) return 0;
                found = rev.to[e];
            }
        }
        return found;
    }

    private void action(boolean write, String family, int ref, int event, Integer value, long pos) {
        if (current == 0 || ref == 0 || event == 0 || value == null || value <= 0 || pos < 0) return;
        Node use = nodes.get(ref);
        if (!use.op().equals("read") || use.decl() == 0 || use.owner() != current) return;
        Node decl = nodes.get(use.decl());
        if (!decl.op().equals("local") || decl.owner() != current || nodes.get(value).owner() != current) return;
        (write ? writes : reads).add(new Action(family, current, use.decl(), event, value, pos));
    }

    @Override int node(Tree t, String op, String name, int decl) {
        int id = super.node(t, op, name, decl);
        if (op.equals("call")) site = id;
        if (op.equals("write") && decl > 0) rebound.add(decl);
        if (op.equals("read") && t instanceof IdentifierTree && site > 0 && decl > 0
            && getCurrentPath().getParentPath().getLeaf() instanceof MethodInvocationTree c
            && c.getArguments().contains(t)) {
            action(false, "array", id, site, id, position(unit,t));
        }
        return id;
    }

    @Override Integer invoke(Tree t, List<? extends ExpressionTree> args, String name) {
        int save = site, oldId = firstId;
        Tree oldFirst = firstArg;
        firstArg = args.isEmpty() ? null : args.get(0);
        firstId = 0;
        try {
            int call = super.invoke(t,args,name);
            if (dump) {
                // Capture the first actual expression from the visitor, independent
                // of generic VariableGraph operand edges.
                if (firstId != 0 && !hasOperand(call,firstId)) throw new IllegalStateException("argument");
                boolean replace = name.equals("replace") && args.size() == 3 &&
                    t instanceof MethodInvocationTree c && c.getMethodSelect().toString().equals("StringUtils.replace")
                    && unit.getImports().stream().anyMatch(x ->
                        x.getQualifiedIdentifier().toString().equals("org.apache.commons.lang.StringUtils"));
                outStream.println("J\t"+call+"\t"+args.size()+"\t"+firstId+"\t"+(replace?1:0));
            }
            return call;
        } finally { site = save; firstId = oldId; firstArg = oldFirst; }
    }

    @Override void edge(Integer a, Integer b, String label) {
        boolean tagged = dump && (label.equals("argument") || label.equals("return"))
            && a != null && b != null && a > 0 && b > 0 && !a.equals(b);
        int nextEdge = rev.count+1;
        if (tagged) {
            if (site == 0 || (label.equals("return") && site != b)) throw new IllegalStateException("site");
            outStream.println("I\t"+nextEdge+"\t"+site);
        }
        super.edge(a,b,label);
        if (tagged && rev.count != nextEdge) throw new IllegalStateException("lost transfer");
    }

    @Override public Integer visitArrayAccess(ArrayAccessTree t, Void v) {
        int id = super.visitArrayAccess(t,v);
        arraySite = id;
        return id;
    }

    @Override public Integer visitAssignment(AssignmentTree t, Void v) {
        Integer rhs = super.visitAssignment(t,v);
        if (t.getVariable() instanceof ArrayAccessTree a && a.getExpression() instanceof IdentifierTree) {
            action(true,"array",uniqueInput(arraySite,"element"),arraySite,rhs,end(t));
        }
        return rhs;
    }

    // Only the message expression. Do not treat strings in a nested function as template text.
    private void literals(ExpressionTree t, List<String> pieces) {
        if (t instanceof ParenthesizedTree p) literals(p.getExpression(),pieces);
        else if (t instanceof BinaryTree b && t.getKind() == Tree.Kind.PLUS) {
            literals(b.getLeftOperand(),pieces);
            literals(b.getRightOperand(),pieces);
        } else if (t instanceof LiteralTree l && l.getValue() instanceof String s && !s.isBlank()) {
            pieces.add(Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8)));
        }
    }

    private void logger(MethodInvocationTree t, int call) {
        String name = nodes.get(call).name().toUpperCase(Locale.ROOT);
        int msg = name.equals("LOG") ? 1 : 0;
        List<? extends ExpressionTree> args = t.getArguments();
        String level = name;
        if (msg == 1) {
            level = "UNKNOWN";
            if (!args.isEmpty() && args.get(0) instanceof MemberSelectTree m &&
                (m.getExpression().toString().equals("Level") ||
                 m.getExpression().toString().equals("java.util.logging.Level"))) {
                level = m.getIdentifier().toString();
            }
        }
        List<String> pieces = new ArrayList<>();
        if (args.size() > msg) literals(args.get(msg),pieces);
        outStream.println("K\t"+call+"\t"+current+"\t"+nodes.get(call).line()+"\t"+level+"\t"+String.join(",",pieces));
    }

    @Override public Integer visitMethodInvocation(MethodInvocationTree t, Void v) {
        int call = super.visitMethodInvocation(t,v);
        if (logRoots.contains(call)) logger(t,call);
        if (!(t.getMethodSelect() instanceof MemberSelectTree m) || !(m.getExpression() instanceof IdentifierTree))
            return call;
        int n = t.getArguments().size();
        String name = m.getIdentifier().toString();
        boolean put = (name.equals("add") || name.equals("append")) && n == 1;
        if (!put && !(name.equals("get") && n == 1) && !(name.equals("toString") && n == 0)) return call;
        if (!(at(t) instanceof ExecutableElement method)) return call;
        String owner = method.getEnclosingElement().toString();
        String family = name.equals("get") || name.equals("add") ? "list" : "buffer";
        if (!(family.equals("list") ? LIST : BUFFER).contains(owner)) return call;
        if (name.equals("get") && !method.getParameters().get(0).asType().toString().equals("int")) return call;
        action(put, family, uniqueInput(call,"receiver"), call, put ? uniqueInput(call,"operand") : call,
               put ? end(t) : position(unit,t));
        return call;
    }

    private void connect() {
        Map<Integer,String> types = new HashMap<>();
        for (var entry : symbols.entrySet()) {
            Element e = entry.getKey();
            int id = entry.getValue();
            if (e.getKind() != ElementKind.LOCAL_VARIABLE || rebound.contains(id)) continue;
            String type = e.asType().toString().split("<",2)[0];
            if (e.asType().getKind() == javax.lang.model.type.TypeKind.ARRAY) types.put(id,"array");
            else if (LIST.contains(type)) types.put(id,"list");
            else if (BUFFER.contains(type)) types.put(id,"buffer");
        }
        Map<Integer,List<Action>> byDecl = new HashMap<>();
        for (Action a : writes) if (a.family.equals(types.get(a.decl)))
            byDecl.computeIfAbsent(a.decl,k -> new ArrayList<>()).add(a);
        for (Action b : reads) {
            if (!b.family.equals(types.get(b.decl))) continue;
            for (Action a : byDecl.getOrDefault(b.decl,List.of())) {
                if (a.owner != b.owner || a.offset > b.offset || a.value == b.value) continue;
                if (b.family.equals("array") && !hasOperand(b.event,b.value)) continue;
                supplemental.add(b.value,a.value,b.family);
                outStream.println("B\t"+b.family+"\t"+b.owner+"\t"+b.decl+"\t"+a.event+"\t"+b.event+
                    "\t"+a.value+"\t"+b.value+"\t"+a.offset+"\t"+b.offset);
            }
        }
    }

    private boolean hasOperand(int call, int value) {
        for (int e = rev.first(call); e != 0; e = rev.link[e])
            if (rev.rel[e].equals("operand") && rev.to[e] == value) return true;
        return false;
    }

    // Per-call upper diagnostic only. This traversal still includes operand shortcuts.
    private void reach(int root, boolean augmented) {
        int[] depth = new int[nodes.size()], queue = new int[nodes.size()];
        Arrays.fill(depth,-1);
        boolean[] seen = new boolean[methods.size()];
        int tail=1;
        queue[0]=root;
        depth[root]=0;
        Edges[] options = augmented ? new Edges[]{rev,supplemental} : new Edges[]{rev};
        for (int head=0; head<tail; head++) {
            int v=queue[head], owner=nodes.get(v).owner();
            if (depth[v]>0 && owner>0 && !seen[owner] && EXPR.contains(nodes.get(v).op())) {
                seen[owner]=true;
                outStream.println("Y\t"+root+"\t"+(augmented?1:0)+"\t"+owner+"\t"+depth[v]);
            }
            for (Edges graph : options) for (int e=graph.first(v); e!=0; e=graph.link[e]) {
                int w=graph.to[e];
                String how=graph.rel[e];
                if (depth[w]>=0 || how.equals("voidReceiver") || how.equals("indexedBuffer")) continue;
                depth[w]=depth[v]+1;
                queue[tail++]=w;
            }
        }
    }

    @Override void output() {
        connect();
        for (int root : logRoots) { reach(root,false); reach(root,true); }
        super.output();
    }
}
