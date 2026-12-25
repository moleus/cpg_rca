public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Pair pair = new Pair(1);
        LOG.info("second " + pair.second()); // LOG
        ping();
    }

    static int fallback() {
        return 9; // CAUSE: return 9 -> return 8
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Pair(int first, int second) {
    Pair(int first) {
        this(first, Main.fallback());
    }
}
