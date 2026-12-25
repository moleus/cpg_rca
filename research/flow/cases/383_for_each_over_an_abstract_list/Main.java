import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Range r = new Range();
        String last = "";
        for (String x : r) {
            last = x;
        }
        LOG.info(last); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Range extends AbstractList<String> {
    @Override
    public String get(int i) {
        return "a" + i; // CAUSE: "a" -> "b"
    }

    @Override
    public int size() {
        return 2;
    }
}
