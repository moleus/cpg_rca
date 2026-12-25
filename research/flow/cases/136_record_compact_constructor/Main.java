public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Range range = new Range(100);
        LOG.info("size " + range.size()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Range(int size) {
    Range {
        size = Math.min(size, Limits.max());
    }
}

class Limits {
    static int max() {
        return 10; // CAUSE: return 10 -> return 20
    }
}
