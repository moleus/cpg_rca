import java.math.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(name(new BigDecimal("1"))); // LOG
        ping();
    }

    static String name(Object o) {
        return "object";
    }

    static String name(Comparable<BigDecimal> q) {
        return "comparable"; // CAUSE: "comparable" -> "ordered"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
