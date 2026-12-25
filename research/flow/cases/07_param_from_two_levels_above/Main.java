public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        heartbeat();
        handle("broker-3"); // CAUSE: "broker-3" -> "broker-4"
    }

    static void handle(String name) {
        dispatch(name, 1);
    }

    static void dispatch(String target, int attempt) {
        report(target);
    }

    static void report(String who) {
        LOG.warn("lost " + who); // LOG
    }

    static void heartbeat() { // NOT
        long beat = 1;
        beat = beat << 3; // EDIT: << 3 -> << 4
    }
}
