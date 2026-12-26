import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Runnable> tasks = new ArrayList<>();
        tasks.add(() -> LOG.info("run")); // LOG
        if (enabled()) {
            for (Runnable t : tasks) {
                t.run();
            }
        }
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
