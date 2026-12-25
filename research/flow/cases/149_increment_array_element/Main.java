public class Main {
    static final Logger LOG = new Logger();
    static int[] counts = new int[2];

    public static void main(String[] args) {
        count();
        LOG.info("first " + counts[0] + " second " + counts[1]); // LOG
        ping();
    }

    static void count() {
        counts[slot()]++;
    }

    static int slot() {
        return 1; // CAUSE: return 1 -> return 0
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
