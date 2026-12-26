public class Main {
    private static int count;

    public static void main(String[] args) {
        StringBuilder text = new StringBuilder();
        Names.write(Names.checked(text));
        skip();
        System.out.println("text " + text); // LOG
    }

    static void skip() { // NOT
        count++; // EDIT: count++ -> count--
    }
}

class Names {
    static StringBuilder checked(StringBuilder out) {
        if (out == null) {
            throw new IllegalArgumentException("out");
        }
        return out;
    }

    static void write(StringBuilder out) {
        out.append("body"); // CAUSE: "body" -> "head"
    }
}
