public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int data[] = new int[size()];
        LOG.info("length " + data.length); // LOG
        ping();
    }

    static int size() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
