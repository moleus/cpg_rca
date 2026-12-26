public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("x " + first(new double[][] {{1}})); // LOG
    }

    static double first(double[][] rows) {
        return rows[0][0] + 1; // CAUSE: + 1 -> + 2
    }

    static double first(double[] row) { // NOT
        return 0; // EDIT: return 0 -> return 5
    }
}
