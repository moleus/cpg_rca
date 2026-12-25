public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        enum Mode {
            FAST, SLOW;

            int wait_() {
                return this == FAST ? 1 : Main.slow();
            }
        }
        Mode mode = Mode.SLOW;
        LOG.info("wait " + mode.wait_()); // LOG
        ping();
    }

    static int slow() {
        return 100; // CAUSE: return 100 -> return 200
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
