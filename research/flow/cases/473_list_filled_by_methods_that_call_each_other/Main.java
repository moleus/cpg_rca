import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static final List<String> FIRST = new ArrayList<>();
    static final List<String> SECOND = new ArrayList<>();

    public static void main(String[] args) {
        even(FIRST, 0, "x");
        odd(SECOND, 0, text());
        LOG.info(FIRST + " " + SECOND); // LOG
        ping();
    }

    static void even(List<String> list, int n, String s) {
        if (n > 0) {
            odd(list, n - 1, s);
        } else {
            put(list, s);
        }
    }

    static void odd(List<String> list, int n, String s) {
        even(list, n, s);
    }

    static void put(List<String> list, String s) {
        list.add(s);
    }

    static String text() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
