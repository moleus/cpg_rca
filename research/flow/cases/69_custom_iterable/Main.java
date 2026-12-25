import java.util.Iterator;

public class Main {
    static final Logger LOG = new Logger();
    static int opened;

    public static void main(String[] args) {
        Range range = new Range(start(), 5);
        int sum = 0;
        for (int v : range) {
            sum += v;
        }
        open();
        LOG.info("sum=" + sum); // LOG
    }

    static int start() {
        return 2; // CAUSE: return 2 -> return 3
    }

    static void open() { // NOT
        opened++; // EDIT: opened++ -> opened--
    }
}

class Range implements Iterable<Integer> {
    private final int from;
    private final int to;

    Range(int from, int to) {
        this.from = from;
        this.to = to;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int next = from;

            @Override
            public boolean hasNext() {
                return next < to; // CAUSE: next < to -> next <= to
            }

            @Override
            public Integer next() {
                return next++;
            }
        };
    }
}
