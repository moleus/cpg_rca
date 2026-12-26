import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> row = new ArrayList<>();
        same(row).add(source());
        LOG.info("" + row); // LOG
        ping();
    }

    static List<String> same(List<String> list) {
        return list;
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
