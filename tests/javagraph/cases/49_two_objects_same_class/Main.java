public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Counter errors = new Counter();
        Counter requests = new Counter();
        onFailure(errors);
        onRequest(requests);
        LOG.warn("errors=" + errors.value()); // LOG
    }

    static void onFailure(Counter counter) {
        counter.add(2); // CAUSE: add(2) -> add(3)
    }

    static void onRequest(Counter counter) { // NOT
        counter.add(100); // EDIT: add(100) -> add(101)
    }
}

class Counter {
    private int total;

    void add(int delta) {
        total += delta;
    }

    int value() {
        return total;
    }
}
