public class Main {
    static final Logger LOG = new Logger();
    static int[][] grid = new int[2][2];

    public static void main(String[] args) {
        put(0);
        LOG.info("cell " + grid[0][0]); // LOG
        ping();
    }

    static void put(int at) {
        int[] row = grid[at];
        row[0] = value();
    }

    static int value() {
        return 9; // CAUSE: return 9 -> return 8
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
