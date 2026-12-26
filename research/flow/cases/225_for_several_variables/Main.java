public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int sum = 0;
        for (int i = 0, j = start(); i < j; i++, j -= step()) {
            sum += j;
        }
        LOG.info("sum " + sum); // LOG
        ping();
    }

    static int start() {
        return 10; // CAUSE: return 10 -> return 12
    }

    static int step() {
        return 1; // CAUSE: return 1 -> return 2
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
