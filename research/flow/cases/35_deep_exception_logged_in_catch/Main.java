public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Metrics metrics = new Metrics();
        try {
            metrics.mark();
            new Fetcher().fetch("t-3");
        } catch (RuntimeException e) {
            LOG.error(e.getMessage()); // LOG
        }
    }
}

class Fetcher {
    void fetch(String partition) {
        new Segment().read(partition, offset());
    }

    long offset() {
        return 500L; // CAUSE: 500L -> 501L
    }
}

class Segment {
    private final long end = 100L;

    void read(String partition, long offset) {
        if (offset > end) {
            throw new IllegalArgumentException("out of range " + offset + " for " + partition); // CAUSE: "out of range " -> "beyond "
        }
    }
}

class Metrics {
    private int marks;

    void mark() { // NOT
        marks++; // EDIT: marks++ -> marks--
    }
}
