public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int size = switch (kind()) {
            case 1 -> {
                int half = base();
                yield half * 2;
            }
            default -> {
                yield 0;
            }
        };
        LOG.info("size " + size); // LOG
        ping();
    }

    static int kind() {
        return 1; // CAUSE: return 1 -> return 2
    }

    static int base() {
        return 8; // CAUSE: return 8 -> return 9
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
