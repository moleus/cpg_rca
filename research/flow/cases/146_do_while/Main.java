public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int n = 0;
        do {
            n++;
        } while (n < limit());
        LOG.info("passes " + n); // LOG
        ping();
    }

    static int limit() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
