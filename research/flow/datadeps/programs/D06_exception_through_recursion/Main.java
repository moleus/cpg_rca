public class Main {
    public static void main(String[] args) {
        String result = "ok";
        try {
            Tree.visit(0);
        } catch (IllegalStateException e) {
            result = "too deep";
        }
        System.out.println(result); // LOG
    }
}

class Tree {
    static int visited;

    static void visit(int level) {
        children(level);
        check(level);
        count();
    }

    static void children(int level) {
        if (level < Limits.depth()) {
            visit(level + 1);
        }
    }

    static void check(int level) {
        if (level > 2) {
            throw new IllegalStateException();
        }
    }

    static void count() { // NOT
        visited++; // EDIT: visited++ -> visited--
    }
}

class Limits {
    static int depth() {
        return 3; // CAUSE: 3 -> 1
    }
}
