package app.tree;

public class Walk {
    private final Visitor visitor;

    public Walk(Visitor visitor) {
        this.visitor = visitor;
    }

    public void run(int n) {
        visitor.visit(n);
    }

    public abstract static class Visitor {
        public abstract void visit(int n);
    }
}
