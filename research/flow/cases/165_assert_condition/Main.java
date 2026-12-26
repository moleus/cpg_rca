public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Main.class.getClassLoader().setDefaultAssertionStatus(true);
        String state = "ok";
        try {
            Guard.check(5);
        } catch (AssertionError e) {
            state = "failed " + e.getMessage();
        }
        LOG.info(state); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Guard {
    static void check(int size) {
        assert size < Limits.max();
    }
}

class Limits {
    static int max() {
        return 10; // CAUSE: return 10 -> return 3
    }
}
