public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show(new Reading(10));
        ping();
    }

    static void show(Object o) {
        if (o instanceof Reading(int raw)) {
            LOG.info("reading " + raw); // LOG
        }
    }

    static int offset() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Reading(int raw) {
    public int raw() {
        return raw + Main.offset();
    }
}
