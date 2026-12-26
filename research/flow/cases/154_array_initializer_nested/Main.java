public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int[][] table = {{1, left()}, {right(), 2}};
        LOG.info("sum " + (table[0][1] + table[1][0])); // LOG
        ping();
    }

    static int left() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static int right() {
        return 5; // CAUSE: return 5 -> return 6
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
