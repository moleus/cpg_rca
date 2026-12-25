public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int parts = source();
        String state;
        try {
            int share = 10 / parts;
            state = "ok";
        } catch (ArithmeticException e) {
            state = "bad";
        }
        LOG.info(state); // LOG
        ping();
    }

    static int source() {
        return 2; // CAUSE: 2 -> 0
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
