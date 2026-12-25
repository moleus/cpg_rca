public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Runnable task = () -> LOG.info("run"); // LOG
        Runner.maybe(task);
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Runner {
    static void maybe(Runnable task) {
        if (enabled()) {
            task.run();
        }
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }
}
