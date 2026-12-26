public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Other().fill(1);
        Object item = new Batch(3);
        int size = twice(item instanceof Batch b ? b.own : 0);
        LOG.info("size " + size); // LOG
    }

    static int twice(int x) {
        return x * 2;
    }
}

class Batch {
    final int own;

    Batch(int x) {
        own = x + 1; // CAUSE: x + 1 -> x + 2
    }
}

class Other {
    int own;

    void fill(int x) { // NOT
        own = x; // EDIT: x -> x + 5
    }
}
