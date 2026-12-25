public class Main {
    static final Logger LOG = new Logger();
    static final int RETRY = 3; // CAUSE: = 3 -> = 4

    public static void main(String[] args) {
        String state = "other";
        switch (code()) {
            case RETRY:
                state = "retry";
                break;
            default:
                break;
        }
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
