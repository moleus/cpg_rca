import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(name(new ArrayDeque<String>())); // LOG
        ping();
    }

    static String name(Object o) {
        return "object";
    }

    static String name(Queue<String> q) {
        return "queue"; // CAUSE: "queue" -> "line"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
