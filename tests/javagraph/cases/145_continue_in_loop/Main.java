public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int sum = 0;
        for (int i = 0; i < 6; i++) {
            if (ignored(i)) {
                continue;
            }
            sum += i;
        }
        LOG.info("sum " + sum); // LOG
        ping();
    }

    static boolean ignored(int i) {
        return i % 2 == 0; // CAUSE: == 0 -> == 1
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
