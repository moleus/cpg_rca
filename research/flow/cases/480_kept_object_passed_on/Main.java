public class Main {
    public static void main(String[] args) {
        StringBuilder text = new StringBuilder();
        Visitor visitor = new Visitor(text);
        visitor.head();
        visitor.count();
        System.out.println("text=" + text); // LOG
    }
}

class Visitor {
    private final StringBuilder out;
    private int visits;

    Visitor(StringBuilder out) {
        this.out = out;
    }

    void head() {
        Names.write(out);
    }

    void count() { // NOT
        visits++; // EDIT: visits++ -> visits--
    }
}

class Names {
    static void write(StringBuilder target) {
        target.append("body"); // CAUSE: "body" -> "head"
    }
}
