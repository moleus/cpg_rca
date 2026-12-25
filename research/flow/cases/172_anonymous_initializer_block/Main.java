import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> names = new ArrayList<>() {
            {
                add(first());
            }
        };
        LOG.info(names.get(0)); // LOG
        ping();
    }

    static String first() {
        return "ann"; // CAUSE: "ann" -> "bob"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
