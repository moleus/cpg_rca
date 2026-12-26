import java.util.function.Supplier;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Other().fill(1);
        Object item = new Task();
        Supplier<Integer> read = () -> item instanceof Task next ? next.own : 0;
        LOG.info("own " + read.get()); // LOG
    }
}

class Task {
    int own = start();

    static int start() {
        return 5; // CAUSE: 5 -> 6
    }
}

class Other {
    int own;

    void fill(int x) { // NOT
        own = x; // EDIT: x -> x + 2
    }
}
