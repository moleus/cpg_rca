public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int attempt = 0;
        while (true) {
            LOG.info("attempt " + attempt++); // LOG
            if (attempt >= limit()) {
                break;
            }
        }
        ping();
    }

    static int limit() {
        return 3; // CAUSE: return 3 -> return 2
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
