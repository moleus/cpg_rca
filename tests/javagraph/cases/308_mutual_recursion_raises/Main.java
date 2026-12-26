public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "ok";
        try {
            Walk.node(5);
        } catch (IllegalStateException e) {
            ping();
        }
        try {
            Walk.list(3);
        } catch (IllegalStateException e) {
            state = "bad";
        }
        LOG.info(state); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Walk {
    static void node(int depth) {
        if (depth < 3) {
            list(depth + 1);
        }
        fail(depth);
    }

    static void list(int depth) {
        if (open()) {
            node(depth + 1);
        }
    }

    static void fail(int depth) {
        throw new IllegalStateException("depth " + depth);
    }

    static boolean open() {
        return true; // CAUSE: true -> false
    }
}
