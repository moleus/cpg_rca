public class Main {
    static final Logger LOG = new Logger();
    static int[] values = {2, 5};

    public static void main(String[] args) {
        scale();
        LOG.info("value " + values[0]); // LOG
        ping();
    }

    static void scale() {
        values[0] *= factor();
    }

    static int factor() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
