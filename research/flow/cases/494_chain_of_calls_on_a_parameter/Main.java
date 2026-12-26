public class Main {
    private static int count;

    public static void main(String[] args) {
        StringBuilder text = new StringBuilder();
        Attribute.html(text, "src", "foo");
        skip();
        System.out.println("text " + text); // LOG
    }

    static void skip() { // NOT
        count++; // EDIT: count++ -> count--
    }
}

class Attribute {
    static void html(StringBuilder out, String key, String value) {
        out.append(key).append("=").append(escape(value));
    }

    static String escape(String value) {
        return value.toUpperCase(); // CAUSE: toUpperCase() -> trim()
    }
}
