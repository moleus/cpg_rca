public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int[] seen = new int[1];
        data(seen)[0] = 7;
        ping();
        LOG.info("seen " + seen[0]); // LOG
    }

    static int[] data(int[] out) {
        out[0] = 5; // CAUSE: = 5 -> = 6
        return new int[1];
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
