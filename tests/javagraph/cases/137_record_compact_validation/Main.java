public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "ok";
        try {
            new Range(15);
        } catch (IllegalArgumentException e) {
            state = "rejected";
        }
        LOG.info(state); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Range(int size) {
    Range {
        if (size > Limits.max()) {
            throw new IllegalArgumentException("big");
        }
    }
}

class Limits {
    static int max() {
        return 10; // CAUSE: return 10 -> return 20
    }
}
