public class Main {
    static final Logger LOG = new Logger();
    static int[][] grid = new int[2][2];

    public static void main(String[] args) {
        put();
        LOG.info("cell " + grid[0][1]); // LOG
        ping();
    }

    static void put() {
        grid[row()][1] = value();
    }

    static int row() {
        return 0; // CAUSE: return 0 -> return 1
    }

    static int value() {
        return 9; // CAUSE: return 9 -> return 8
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
