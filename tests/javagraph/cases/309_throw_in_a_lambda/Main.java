import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "ok";
        try {
            Checks.all(List.of("a"));
        } catch (IllegalStateException e) {
            state = "bad";
        }
        LOG.info(state); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Checks {
    static void all(List<String> items) {
        items.forEach(x -> {
            if (Limits.closed()) {
                throw new IllegalStateException();
            }
        });
    }
}

class Limits {
    static boolean closed() {
        return false; // CAUSE: false -> true
    }
}
