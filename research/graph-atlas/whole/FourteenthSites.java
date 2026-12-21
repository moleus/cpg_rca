import com.sun.source.tree.ExpressionTree;
import com.sun.source.tree.Tree;
import com.sun.source.util.Trees;
import java.io.PrintStream;
import java.util.Arrays;
import java.util.List;

/** Attach call IDs to the exact winning edges of Whole.search, without a new search. */
final class FourteenthSites extends VariableCoverage {
    private int currentSite;
    private int[] sites = new int[1024];

    FourteenthSites(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees, s, out, dump);
    }

    @Override Integer invoke(Tree t, List<? extends ExpressionTree> args, String name) {
        int enclosing = currentSite;
        // VariableGraph.invoke creates this node before scanning any arguments.
        currentSite = next + 1;
        try {
            int id = super.invoke(t, args, name);
            if (id != currentSite) throw new IllegalStateException("call node changed");
            return id;
        } finally {
            currentSite = enclosing;
        }
    }

    @Override void edge(Integer a, Integer b, String label) {
        int before = rev.count;
        super.edge(a,b,label);
        if (rev.count == before || !(label.equals("argument") || label.equals("return"))) return;
        if (rev.count != before + 1) throw new IllegalStateException("edge numbering");
        if (rev.count >= sites.length) sites = Arrays.copyOf(sites, rev.to.length);
        if (currentSite > 0) {
            if (!nodes.get(currentSite).op().equals("call") ||
                (label.equals("return") && b != currentSite))
                throw new IllegalStateException("site mismatch");
            sites[rev.count] = currentSite;
        }
    }

    void selected(int mode, int node, int parent, int e, String rel) {
        if (rev.to[e]!=node || !rel.equals(rev.rel[e]))
            throw new IllegalStateException("wrong selected edge");
        if (rel.equals("argument") || rel.equals("return"))
            outStream.println("I\t"+mode+"\t"+node+"\t"+parent+"\t"+e+"\t"+rel+"\t"+sites[e]);
    }
}
