import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<List<String>> rows = new ArrayList<>();
        rows.add(new ArrayList<>());
        for (List<String> row : rows) {
            row.add(source());
        }
        LOG.info("" + rows); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
