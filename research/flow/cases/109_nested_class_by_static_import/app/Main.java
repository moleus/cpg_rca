package app;

import static app.tree.Walk.Visitor;

import app.tree.Walk;

public class Main {
    public static void main(String[] args) {
        Counter counter = new Counter();
        new Walk(counter).run(3);
        System.out.println("seen=" + counter.seen); // LOG
    }

    static class Counter extends Visitor {
        int seen;

        @Override
        public void visit(int n) {
            seen += n; // CAUSE: seen += n -> seen += n + 1
        }

        void clear() { // NOT
            seen = 0; // EDIT: seen = 0 -> seen = 1
        }
    }
}
