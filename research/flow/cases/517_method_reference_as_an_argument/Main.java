import java.util.function.Supplier;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        ping();
        LOG.info("v " + new Main().run()); // LOG
    }

    int run() {
        return call(this::answer);
    }

    int answer() {
        return 1; // CAUSE: return 1 -> return 2
    }

    int call(Supplier<Integer> s) {
        return s.get();
    }

    int call(int v) { // NOT
        return 0; // EDIT: return 0 -> return 5
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
