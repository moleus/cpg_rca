public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = switch (code()) {
            case Codes.RETRY -> "retry";
            default -> "other";
        };
        LOG.info(state); // LOG
        ping();
    }

    static int code() {
        return 3;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Codes {
    static final int RETRY = 3; // CAUSE: = 3 -> = 4
}
