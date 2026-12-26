public class Main {
    public static void main(String[] args) {
        StringBuilder text = new StringBuilder();
        Page.render(0, text);
        System.out.println("page " + text); // LOG
    }
}

class Page {
    static int rendered;

    static void render(int level, StringBuilder out) {
        children(level, out);
        text(out);
        count();
    }

    static void children(int level, StringBuilder out) {
        if (level < Limits.depth()) {
            render(level + 1, out);
        }
    }

    static void text(StringBuilder out) {
        out.append("x");
    }

    static void count() { // NOT
        rendered++; // EDIT: rendered++ -> rendered--
    }
}

class Limits {
    static int depth() {
        return 3; // CAUSE: 3 -> 1
    }
}
