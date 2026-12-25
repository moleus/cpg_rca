import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static final List<String> ROW = new ArrayList<>();
    static int depth = 1;

    public static void main(String[] args) {
        load();
        show();
        ping();
    }

    static void load() {
        first().add("x");
        second().add(text());
    }

    static void show() {
        LOG.info("" + ROW); // LOG
    }

    static List<String> first() {
        if (depth-- > 0) {
            return second();
        }
        return ROW;
    }

    static List<String> second() {
        return first();
    }

    static String text() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
