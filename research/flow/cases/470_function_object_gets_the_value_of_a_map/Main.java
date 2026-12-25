import java.util.*;
import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    static String seen = "none";

    public static void main(String[] args) {
        Map<String, String> rows = new HashMap<>();
        rows.put("k", value());
        rows.computeIfPresent("k", new Reader());
        LOG.info(seen); // LOG
        ping();
    }

    static String value() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Reader implements BiFunction<String, String, String> {
    @Override
    public String apply(String key, String old) {
        Main.seen = old;
        return old;
    }
}
