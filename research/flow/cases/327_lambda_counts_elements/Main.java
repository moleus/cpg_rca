import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static int count = 0;

    public static void main(String[] args) {
        source().forEach(x -> count++);
        show();
        ping();
    }

    static void show() {
        LOG.info("" + count); // LOG
    }

    static List<String> source() {
        return List.of("a"); // CAUSE: "a" -> "a", "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
