public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int total = 0;
        switch (code()) {
            case 2:
                total += extra();
            case 1:
                total += base();
                break;
            default:
                total = -1;
        }
        LOG.info("total " + total); // LOG
        ping();
    }

    static int code() {
        return 2; // CAUSE: return 2 -> return 1
    }

    static int extra() {
        return 10; // CAUSE: return 10 -> return 11
    }

    static int base() {
        return 1; // CAUSE: return 1 -> return 2
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
