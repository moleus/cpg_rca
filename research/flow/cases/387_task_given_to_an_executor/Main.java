import java.util.concurrent.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Runner.maybe(() -> LOG.info("run")); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Runner {
    static void maybe(Runnable task) {
        if (enabled()) {
            CompletableFuture.runAsync(task).join();
        }
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }
}
