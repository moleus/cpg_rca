import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.util.Base64;
import java.nio.charset.StandardCharsets;

final class LogSites extends TreeScanner<Void,String> {
    final CompilationUnitTree unit;
    final SourcePositions positions;
    final int path;
    String owner = "";

    LogSites(CompilationUnitTree u, JavacTask job, int path) {
        this.unit = u;
        this.positions = Trees.instance(job).getSourcePositions();
        this.path = path;
    }

    int line(long at) {
        return at < 0 ? 0 : (int)unit.getLineMap().getLineNumber(at);
    }

    @Override public Void visitClass(ClassTree t, String scope) {
        String previous = owner;
        owner = t.getSimpleName().toString();
        try { return super.visitClass(t, ""); }
        finally { owner = previous; }
    }

    @Override public Void visitMethod(MethodTree t, String ignored) {
        String name = t.getName().toString();
        if (name.equals("<init>") && !owner.isEmpty()) name = owner;
        int lo = line(positions.getStartPosition(unit,t));
        long end = positions.getEndPosition(unit,t);
        int hi = end < 0 ? lo : line(Math.max(0,end-1));
        String key = path + "\t" + lo + "-" + hi + " " + name;
        System.out.println("M\t" + key);
        return super.visitMethod(t, key);
    }

    void strings(ExpressionTree expr, String key, String op, int at) {
        if (expr instanceof ParenthesizedTree group) {
            strings(group.getExpression(),key,op,at);
        } else if (expr instanceof BinaryTree concat && expr.getKind()==Tree.Kind.PLUS) {
            strings(concat.getLeftOperand(),key,op,at);
            strings(concat.getRightOperand(),key,op,at);
        } else if (expr instanceof LiteralTree value && value.getValue() instanceof String s && !s.isBlank()) {
            String encoded = Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));
            System.out.println("L\t" + key + "\t" + owner + "\t" + op + "\t" + at + "\t" + encoded);
        }
    }

    @Override public Void visitMethodInvocation(MethodInvocationTree t, String key) {
        var select = t.getMethodSelect();
        String op = select instanceof MemberSelectTree m ? m.getIdentifier().toString() :
            select instanceof IdentifierTree i ? i.getName().toString() : "";
        if (switch(op) {
            case "trace","debug","info","warn","error","fatal","log","warning","severe","fine",
                 "traceOrDebug","traceTrace","logTrace","logDebug","logInfo","logWarn","logError","logFatal" -> true;
            default -> false;
        }) {
            int at = line(positions.getStartPosition(unit,t));
            for(var a : t.getArguments()) strings(a, key.isEmpty() ? path + "\t" : key, op, at);
        }
        return super.visitMethodInvocation(t,key);
    }

    @Override public Void visitNewClass(NewClassTree t, String key) {
        String name = t.getIdentifier().toString();
        if (name.endsWith("Exception") || name.endsWith("Error")) {
            int at = line(positions.getStartPosition(unit,t));
            for(var a : t.getArguments()) strings(a,key.isEmpty() ? path + "\t" : key,"exception",at);
        }
        return super.visitNewClass(t,key);
    }
}
