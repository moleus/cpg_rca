import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("items " + items()); // LOG
        ping();
    }

    static List<String> items() {
        List<String> out = new ArrayList<>();
        try {
            out.add("a");
            return out;
        } finally {
            out.add(suffix());
        }
    }

    static String suffix() {
        return "z"; // CAUSE: "z" -> "y"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
