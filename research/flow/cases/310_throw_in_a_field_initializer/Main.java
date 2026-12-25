public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "ok";
        try {
            new Box("a");
        } catch (IllegalStateException e) {
            state = "bad";
        }
        LOG.info(state); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Box {
    final int size = Limits.max();
    final String name;

    Box(String name) {
        this.name = name;
    }
}

class Limits {
    static int max() {
        if (closed()) {
            throw new IllegalStateException();
        }
        return 1;
    }

    static boolean closed() {
        return false; // CAUSE: false -> true
    }
}
