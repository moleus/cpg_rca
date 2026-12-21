import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import java.util.*;
import java.util.regex.Pattern;
import java.nio.charset.StandardCharsets;
import java.security.*;

/** Inspect pre-attribution throw syntax, then resolve only digest-matched sites. */
final class ThrowSites extends TreePathScanner<Void,Integer> {
    record Hit(int method, int line, String sourceName, String digest, TreePath creation) {}
    final Whole g;
    final List<Hit> hits = new ArrayList<>();
    final Set<String> digests;
    static final Pattern LINE = Pattern.compile("\\R");
    static final Pattern EDGE = Pattern.compile("^\\h+|\\h+$");

    ThrowSites(Whole graph, Set<String> digests) {
        this.g = graph;
        this.digests = digests;
    }
    static String hash(String literal) {
        String first = EDGE.matcher(LINE.split(literal,2)[0]).replaceAll("");
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(first.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }
    @Override public Void visitClass(ClassTree t, Integer owner) {
        // An initializer of a nested class is not a statement of the enclosing method.
        return super.visitClass(t,0);
    }
    @Override public Void visitMethod(MethodTree t, Integer owner) {
        return super.visitMethod(t,Objects.requireNonNull(g.methodIds.get(t)));
    }
    static String spelling(Tree type) {
        if (type instanceof AnnotatedTypeTree a) return spelling(a.getUnderlyingType());
        if (type instanceof ParameterizedTypeTree p) return spelling(p.getType());
        if (type instanceof MemberSelectTree m) return m.getIdentifier().toString();
        if (type instanceof IdentifierTree i) return i.getName().toString();
        return "";
    }
    @Override public Void visitThrow(ThrowTree t, Integer owner) {
        g.count("throws");
        if (t.getExpression() instanceof NewClassTree n) {
            g.count("direct");
            if (!n.getArguments().isEmpty() && n.getArguments().get(0) instanceof LiteralTree lit
                && lit.getValue() instanceof String value) {
                g.count("literal");
                String digest=hash(value);
                if (digests.contains(digest)) {
                    var path=getCurrentPath();
                    hits.add(new Hit(owner,g.line(path.getCompilationUnit(),t),
                        spelling(n.getIdentifier()),digest,new TreePath(path,n)));
                }
            }
        }
        return super.visitThrow(t,owner);
    }
    void run(JavacTask task,List<CompilationUnitTree> units) throws Exception {
        for (var unit:units) scan(unit,0);
        if (!hits.isEmpty()) {
            g.count("attributed");
            task.analyze();
        }
        for (var h:hits) {
            var n=(NewClassTree)h.creation.getLeaf();
            var id=new TreePath(h.creation,n.getIdentifier());
            TypeMirror mirror=g.trees.getTypeMirror(id);
            Element constructor=g.trees.getElement(h.creation);
            boolean bound=constructor instanceof ExecutableElement
                && constructor.getKind()==ElementKind.CONSTRUCTOR;
            String resolved="";
            if (mirror!=null && mirror.getKind()==TypeKind.DECLARED
                && ((DeclaredType)mirror).asElement() instanceof TypeElement type
                && type.getNestingKind()!=NestingKind.LOCAL && type.getQualifiedName().length()>0)
                resolved=task.getElements().getBinaryName(type).toString();
            g.outStream.println(String.join("\t","H",Integer.toString(h.method),Integer.toString(h.line),
                h.digest,h.sourceName,resolved,mirror==null?"ABSENT":mirror.getKind().name(),bound?"1":"0"));
        }
    }
}
